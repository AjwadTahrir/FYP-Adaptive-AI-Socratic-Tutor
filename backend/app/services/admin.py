"""Researcher tools: overview, policy replay, decision review sample, kappa, export."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app.db import Base
from app.models import (Decision, DecisionRating, Participant, PolicyVersion, Problem, Session, Signal,
                        TestAttempt, Turn, User, now)
from app.policy import engine as pe
from app.services import study
from app.stats import cohens_kappa

ATTRITION_GRACE_DAYS = 3     # delayed test counted as overdue this many days after it opens


# ---------------------------------------------------------------- participants

def participants(db: DB) -> list[dict]:
    """One row per participant for the researcher's list (withdrawals). Pseudonymous codes only;
    no profile answers, so the list cannot be used to pick someone out."""
    out = []
    for p in db.scalars(select(Participant).order_by(Participant.seq.desc())):
        opens = study.delayed_opens_at(p)
        out.append({"participant_id": p.participant_id, "condition": p.condition, "stage": study.stage(db, p),
                    "joined_at": study.aware(p.consented_at).isoformat() if p.consented_at else None,
                    "delayed_opens_at": opens.isoformat() if opens else None})
    return out


# ---------------------------------------------------------------- overview

def overview(db: DB) -> dict:
    conds = list(pe.CONDITIONS) + ["unassigned"]
    funnel = {c: {"joined": 0, "pretest": 0, "session1_completed": 0, "delayed_done": 0,
                  "delayed_due": 0, "delayed_overdue": 0} for c in conds}
    stages: dict[str, int] = defaultdict(int)
    for p in db.scalars(select(Participant)):
        c = p.condition or "unassigned"
        f = funnel[c]
        done = study.attempts(db, p)
        st = study.stage(db, p)
        stages[st] += 1
        f["joined"] += 1
        f["pretest"] += "pre" in done
        f["session1_completed"] += p.session1_completed_at is not None
        f["delayed_done"] += "delayed" in done
        if st == "delayed":
            f["delayed_due"] += 1
            if now() >= study.delayed_opens_at(p) + timedelta(days=ATTRITION_GRACE_DAYS):
                f["delayed_overdue"] += 1
    sessions = list(db.scalars(select(Session)))
    total = {k: sum(f[k] for f in funnel.values()) for k in funnel["unassigned"]}
    return {
        "participants": total["joined"],
        "by_condition": {c: funnel[c]["joined"] for c in conds},
        "by_stage": dict(stages),
        "sessions_started": len(sessions),
        "sessions_completed": sum(1 for s in sessions if s.ended_at is not None),
        "delayed_due": total["delayed_due"],
        "funnel": funnel,
        # attrition: completed session 1 but the delayed test is overdue (> grace days after it opened)
        "attrition": {c: {"overdue": funnel[c]["delayed_overdue"], "of": funnel[c]["session1_completed"]}
                      for c in conds},
        "attrition_grace_days": ATTRITION_GRACE_DAYS,
    }


# ---------------------------------------------------------------- policies

def policy_config(pv: PolicyVersion) -> pe.PolicyConfig:
    return pe.PolicyConfig(weights=dict(pv.weights), lower=pv.lower_threshold, upper=pv.upper_threshold,
                           version_id=pv.version_id)


def policy_out(pv: PolicyVersion) -> dict:
    return {"version_id": pv.version_id, "weights": pv.weights, "lower": pv.lower_threshold,
            "upper": pv.upper_threshold, "frozen": pv.frozen, "active": pv.active, "notes": pv.notes,
            "created_at": pv.created_at.isoformat() if pv.created_at else None}


def logged_turns(db: DB, conditions: tuple) -> dict[int, list[tuple[Signal, Decision]]]:
    """Per session, the logged (signals, decision) pairs in turn order."""
    rows = db.execute(select(Turn.session_id, Signal, Decision)
                      .join(Signal, Signal.turn_id == Turn.turn_id)
                      .join(Decision, Decision.turn_id == Turn.turn_id)
                      .join(Session, Session.session_id == Turn.session_id)
                      .where(Session.condition.in_(conditions))
                      .order_by(Turn.session_id, Turn.turn_id)).all()
    out: dict[int, list] = defaultdict(list)
    for sid, sig, dec in rows:
        out[sid].append((sig, dec))
    return out


def to_turn_signals(sig: Signal) -> pe.TurnSignals:
    return pe.TurnSignals(e=sig.errors_norm, h=sig.hints_norm, t=sig.rt_norm, c=sig.webcam_conf,
                          stuck=sig.self_report == "stuck", consecutive_errors=sig.consecutive_errors or 0,
                          behaviour=sig.behaviour or pe.DISCUSSING, new_problem=bool(sig.new_problem))


def replay(db: DB, pv: PolicyVersion, drop_webcam: bool = False,
           conditions: tuple = (pe.ADAPTIVE,), max_examples: int = 50) -> dict:
    """Re-run logged signals through a policy version (FR10-5) and count changed decisions.
    Sessions are replayed with the adaptive policy; the comparison is with what was logged."""
    cfg = policy_config(pv)
    n = 0
    changed = {"support_level": 0, "mode": 0, "action": 0, "any": 0}
    examples = []
    sessions = logged_turns(db, conditions)
    for sid, pairs in sessions.items():
        new = pe.replay([to_turn_signals(s) for s, _ in pairs], cfg, pe.ADAPTIVE, drop_webcam=drop_webcam)
        for (sig, old), d in zip(pairs, new):
            n += 1
            # a why_cap turn was logged as challenge; the policy itself said ask_why
            old_action = "ask_why" if old.reason == "why_cap" else old.action
            diff = {"support_level": old.support_level != d.support_level, "mode": old.mode != d.mode,
                    "action": old_action != d.action}
            for k, v in diff.items():
                changed[k] += v
            if any(diff.values()):
                changed["any"] += 1
                if len(examples) < max_examples:
                    examples.append({"decision_id": old.decision_id, "session_id": sid,
                                     "old": {"level": old.support_level, "mode": old.mode, "action": old_action},
                                     "new": {"level": d.support_level, "mode": d.mode, "action": d.action,
                                             "struggle_score": d.struggle_score}})
    return {"version_id": pv.version_id, "drop_webcam": drop_webcam, "conditions": list(conditions),
            "sessions": len(sessions), "decisions": n, "changed": changed,
            "changed_share": round(changed["any"] / n, 4) if n else None, "examples": examples}


# ---------------------------------------------------------------- decision review

def draw_sample(db: DB, n: int, seed: Optional[int] = None) -> dict:
    """Add n random decisions (not yet sampled) to the review sample."""
    pool = list(db.scalars(select(Decision.decision_id).where(Decision.in_review_sample.is_(False))))
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    picked = rng.sample(pool, min(n, len(pool)))
    for d in db.scalars(select(Decision).where(Decision.decision_id.in_(picked))):
        d.in_review_sample = True
    db.commit()
    total = len(list(db.scalars(select(Decision.decision_id).where(Decision.in_review_sample.is_(True)))))
    return {"added": len(picked), "sample_size": total}


def _shuffle_key(decision_id: int) -> str:
    # fixed, condition-blind presentation order that does not follow participant order
    return hashlib.sha256(f"review-{decision_id}".encode()).hexdigest()


def next_for_rater(db: DB, rater: User) -> Optional[dict]:
    sample = list(db.scalars(select(Decision.decision_id).where(Decision.in_review_sample.is_(True))))
    rated = set(db.scalars(select(DecisionRating.decision_id).where(DecisionRating.rater_id == rater.user_id)))
    todo = sorted((d for d in sample if d not in rated), key=_shuffle_key)
    progress = {"rated": len(rated & set(sample)), "total": len(sample)}
    if not todo:
        return {"decision": None, "progress": progress}
    return {"decision": review_view(db, db.get(Decision, todo[0])), "progress": progress}


def review_view(db: DB, d: Decision) -> dict:
    """What a rater sees. The condition is hidden, and so are fields that give it away
    (support level, reason, policy version)."""
    lt = db.get(Turn, d.turn_id)
    sig = db.get(Signal, d.turn_id)
    reply = db.get(Turn, d.reply_turn_id) if d.reply_turn_id else None
    prob = db.get(Problem, lt.problem_id) if lt.problem_id else None
    before = list(db.scalars(select(Turn).where(Turn.session_id == lt.session_id, Turn.problem_id == lt.problem_id,
                                                Turn.turn_id < lt.turn_id).order_by(Turn.turn_id)))
    return {
        "decision_id": d.decision_id,
        "problem": {"title": prob.title, "prompt": prob.prompt, "reference": prob.reference_solution} if prob else None,
        "context": [_turn_view(t) for t in before[-10:]],
        "learner_turn": _turn_view(lt),
        "signals": {"e": sig.errors_norm, "h": sig.hints_norm, "t": sig.rt_norm, "c": sig.webcam_conf,
                    "struggle_score": sig.struggle_score, "suggested_level": d.suggested_level,
                    "behaviour": sig.behaviour, "consecutive_errors": sig.consecutive_errors,
                    "self_report": sig.self_report, "reasoning_level": sig.quality} if sig else None,
        "decision": {"mode": d.mode, "action": d.action},
        "tutor_reply": reply.message if reply else None,
    }


def _turn_view(t: Turn) -> dict:
    return {"role": t.role, "kind": t.kind, "message": t.message, "pattern": t.pattern,
            "is_correct": t.is_correct}


def kappa_report(db: DB) -> dict:
    """Cohen's kappa for every pair of raters over the decisions both rated."""
    by_rater: dict[int, dict[int, DecisionRating]] = defaultdict(dict)
    for r in db.scalars(select(DecisionRating)):
        by_rater[r.rater_id][r.decision_id] = r
    roles = {u.user_id: u.role for u in db.scalars(select(User))}
    raters = sorted(by_rater)
    pairs = []
    for i, a in enumerate(raters):
        for b in raters[i + 1:]:
            common = sorted(set(by_rater[a]) & set(by_rater[b]))
            ra = [by_rater[a][d] for d in common]
            rb = [by_rater[b][d] for d in common]
            entry = {"raters": [f"{roles.get(a)}#{a}", f"{roles.get(b)}#{b}"], "n": len(common),
                     "rating": _agreement([x.rating for x in ra], [x.rating for x in rb]), "criteria": {}}
            keys = sorted({k for x in ra + rb for k in (x.criteria or {})})
            for k in keys:
                pa = [(x.criteria or {}).get(k) for x in ra]
                pb = [(x.criteria or {}).get(k) for x in rb]
                keep = [(u, v) for u, v in zip(pa, pb) if u is not None and v is not None]
                entry["criteria"][k] = _agreement([u for u, _ in keep], [v for _, v in keep])
            pairs.append(entry)
    return {"pairs": pairs}


def _agreement(a: list, b: list) -> dict:
    n = len(a)
    return {"n": n, "kappa": cohens_kappa(a, b),
            "percent_agreement": round(sum(x == y for x, y in zip(a, b)) / n, 4) if n else None}


# ---------------------------------------------------------------- export

EXCLUDED_TABLES = ("users",)          # logins (emails, password hashes) never leave the database


def export_zip(db: DB) -> bytes:
    """CSV per table, keyed by pseudonymous participant IDs only, plus scores.csv for analysis."""
    roles = {u.user_id: u.role for u in db.scalars(select(User))}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for table in Base.metadata.sorted_tables:
            if table.name in EXCLUDED_TABLES:
                continue
            cols = [c.name for c in table.columns]
            rows = db.execute(select(table)).all()
            if table.name == "decision_ratings":           # rater as role#n, not a user account
                cols = [("rater" if c == "rater_id" else c) for c in cols]
                rows = [tuple(f"{roles.get(v)}#{v}" if c == "rater_id" else v
                              for c, v in zip([c.name for c in table.columns], r)) for r in rows]
            z.writestr(f"{table.name}.csv", _csv(cols, rows))
        z.writestr("scores.csv", _csv(*_scores(db)))
    return buf.getvalue()


def _scores(db: DB) -> tuple[list, list]:
    cols = ["participant_id", "condition", "stratum", "form_order", "pre", "post", "delayed", "max_score",
            "pre_at", "post_at", "delayed_at"]
    rows = []
    for p in db.scalars(select(Participant).order_by(Participant.seq)):
        a = study.attempts(db, p)
        get = lambda t, f: getattr(a[t], f) if t in a else None  # noqa: E731
        mx = next((x.max_score for x in a.values()), None)
        rows.append([p.participant_id, p.condition, p.stratum, p.form_order, get("pre", "score"),
                     get("post", "score"), get("delayed", "score"), mx, get("pre", "submitted_at"),
                     get("post", "submitted_at"), get("delayed", "submitted_at")])
    return cols, rows


def _csv(cols: list, rows: list) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    for r in rows:
        w.writerow([_cell(v) for v in r])
    return out.getvalue()


def _cell(v):
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v
