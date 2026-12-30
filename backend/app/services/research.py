"""Research tools of the revised design: policy replay, Study 1 (diagnosis accuracy), Study 2 (blinded
comparison of the two policies) and the figures on the researcher's overview."""
from __future__ import annotations

import hashlib
import random
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Optional

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session as DB

from app.course.base import UNKNOWN, CourseModule
from app.course.registry import STUDY_COURSE, for_skill, get
from app.llm import client as llm
from app.models import (Decision, DiagnosisItem, DiagnosisLabel, DiagnosisRow, LearnerEvent, Participant, PolicyReply,
                        PolicyReplyRating, PolicyVersion, Problem, Session, Signal, Turn, User, now)
from app.policy import klass as k
from app.services import klass_study, klass_tutor, study
from app.services.admin import ATTRITION_GRACE_DAYS
from app.services.tutor import problem_dict
from app.stats import classification_report, cohens_kappa, weighted_kappa

PATH = (k.CHECK_QUESTION, k.NEXT_PROBLEM, k.ASK_WHY)
RATING_VALUE = {"appropriate": 2, "partly_appropriate": 1, "not_appropriate": 0}


# ---------------------------------------------------------------- overview

def overview(db: DB) -> dict:
    people = list(db.scalars(select(Participant).where(Participant.design == "klass")))
    stages: Counter = Counter()
    due = overdue = finished = 0
    for p in people:
        if p.mode != "study":
            continue
        st = study.stage(db, p)
        stages[st] += 1
        finished += p.session1_completed_at is not None
        if st == "delayed":
            due += 1
            overdue += now() >= study.delayed_opens_at(p) + timedelta(days=ATTRITION_GRACE_DAYS)
    dx = db.execute(select(func.count(), func.sum(cast(DiagnosisRow.is_unknown, Integer)),
                           func.max(DiagnosisRow.time_ms))).one()
    gen = dict(db.execute(select(Decision.generation_status, func.count()).join(Turn, Turn.turn_id == Decision.turn_id)
                          .join(Session, Session.session_id == Turn.session_id).where(Session.skill_id.is_not(None))
                          .group_by(Decision.generation_status)).all())
    return {"study_learners": sum(stages.values()), "open_learners": sum(p.mode == "open" for p in people),
            "stages": dict(stages), "session1_completed": finished, "delayed_due": due, "delayed_overdue": overdue,
            "grace_days": ATTRITION_GRACE_DAYS, **klass_study.allocation_table(db),
            "diagnoses": {"total": dx[0], "unknown": int(dx[1] or 0), "slowest_ms": dx[2]},
            "replies": {s: gen.get(s, 0) for s in ("ok", "regenerated", "fallback")}}


# ---------------------------------------------------------------- replay (FR15-4)

def logged_sessions(db: DB) -> dict[int, list]:
    rows = db.execute(select(Session, Turn, Signal, Decision, DiagnosisRow)
                      .join(Turn, Turn.session_id == Session.session_id).join(Signal, Signal.turn_id == Turn.turn_id)
                      .join(Decision, Decision.turn_id == Turn.turn_id)
                      .outerjoin(DiagnosisRow, DiagnosisRow.turn_id == Turn.turn_id)
                      .where(Session.skill_id.is_not(None)).order_by(Turn.turn_id)).all()
    seen = {e.turn_id: e.status_after for e in db.scalars(select(LearnerEvent).where(LearnerEvent.kind == "seen"))}
    out: dict[int, list] = defaultdict(list)
    for r in rows:
        out[r[0].session_id].append((*r, seen.get(r[1].turn_id)))
    return out


def replay_session(rows: list, cfg: k.Config, condition: str) -> list[k.Choice]:
    """Run the recorded signals and diagnoses through a policy. The state of a misconception is the recorded
    one: it includes the help this learner really saw, so both versions start from the same history."""
    out, state = [], k.State()
    last: dict[int, tuple] = {}
    asked: set[int] = set()
    for _, t, sig, dec, dx, status in rows:
        if dx is not None:
            last[t.problem_id] = (dx.misconception_id, status)
        target, st = last.get(t.problem_id, (None, None))
        c = k.choose(k.Situation(
            e=sig.errors_norm, h=sig.hints_norm, t=sig.rt_norm, stuck=sig.self_report == "stuck", hint=t.kind == "hint",
            consecutive_errors=sig.consecutive_errors or 0, new_problem=bool(sig.new_problem),
            correct=dec.action in PATH, helped=bool(t.help_used), reasoning=sig.quality, asked_why=t.problem_id in asked,
            target=target, status=st), cfg, state, condition)
        state = c.state
        if dec.action == k.ASK_WHY:
            asked.add(t.problem_id)
        out.append(c)
    return out


def replay(db: DB, pv: PolicyVersion, use_diagnosis: bool) -> dict:
    """What this version would have done on every recorded turn, compared with what was done."""
    cfg = klass_tutor.policy_config(pv)
    condition = k.DIAGNOSIS if use_diagnosis else k.STRUGGLE
    sessions, n, levels, actions, examples = logged_sessions(db), 0, 0, 0, []
    for rows in sessions.values():
        for (s, t, _, dec, *_x), c in zip(rows, replay_session(rows, cfg, condition)):
            n += 1
            old = k.CHECK_QUESTION if (dec.basis or "").endswith("no check question is available") else dec.action
            dl, da = dec.support_level != c.level, old != c.action
            levels, actions = levels + dl, actions + da
            if (dl or da) and len(examples) < 30:
                examples.append({"decision_id": dec.decision_id, "pattern": t.pattern, "condition": s.condition,
                                 "old": {"level": dec.support_level, "action": old},
                                 "new": {"level": c.level, "action": c.action}})
    return {"version_id": pv.version_id, "use_diagnosis": use_diagnosis and pv.uses_diagnosis, "sessions": len(sessions),
            "decisions": n, "level_changes": levels, "action_changes": actions, "examples": examples}


# ---------------------------------------------------------------- Study 1: is the diagnosis right?

def collect_answers(db: DB, n: int, seed: Optional[int] = None) -> dict:
    """Add up to n distinct wrong answers to the labelling set. One learner sending the same pattern to the same
    problem again counts once."""
    rows = db.execute(select(Turn.turn_id, Session.participant_id, Turn.problem_id, Turn.pattern)
                      .join(Session, Session.session_id == Turn.session_id)
                      .join(DiagnosisRow, DiagnosisRow.turn_id == Turn.turn_id).order_by(Turn.turn_id)).all()
    first: dict[tuple, int] = {}
    for tid, who, pid, pat in rows:
        first.setdefault((who, pid, pat), tid)
    have = set(db.scalars(select(DiagnosisItem.turn_id)))
    pool = [t for t in first.values() if t not in have]
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    picked = rng.sample(pool, min(n, len(pool)))
    db.add_all(DiagnosisItem(turn_id=t) for t in picked)
    db.commit()
    return {"added": len(picked), "items": len(have) + len(picked), "distinct_answers": len(first)}


def _order(kind: str, i: int) -> str:
    return hashlib.sha256(f"{kind}-{i}".encode()).hexdigest()


def next_answer(db: DB, rater: User) -> dict:
    """Blind: no engine result, no version of the tutor, no learner."""
    ids = list(db.scalars(select(DiagnosisItem.item_id)))
    done = set(db.scalars(select(DiagnosisLabel.item_id).where(DiagnosisLabel.rater_id == rater.user_id)))
    todo = sorted((i for i in ids if i not in done), key=lambda i: _order("s1", i))
    course = _item_course(db, db.get(DiagnosisItem, todo[0])) if todo else get(STUDY_COURSE)
    out = {"progress": {"rated": len(done), "total": len(ids)}, "item": None, "course": course.course,
           "labels": [{"code": m.code, "name": m.name, "description": m.description, "example": m.example,
                       "example_task": m.example_task} for m in course.misconceptions]}
    if todo:
        item = db.get(DiagnosisItem, todo[0])
        t = db.get(Turn, item.turn_id)
        p = db.get(Problem, t.problem_id)
        chk = course.check(t.pattern, problem_dict(p)["tests"])
        out["item"] = {"item_id": item.item_id, "prompt": p.prompt, "pattern": t.pattern, "message": t.message,
                       "failing": [{"text": x, "should_match": m} for x, m in chk.failing]}
    return out


def _item_course(db: DB, item: DiagnosisItem) -> CourseModule:
    return for_skill(db.get(Problem, db.get(Turn, item.turn_id).problem_id).skill_id)


def _valid_label(course: CourseModule, label: str) -> bool:
    return label == UNKNOWN or label in {m.code for m in course.misconceptions}


def add_label(db: DB, rater: User, item_id: int, label: str) -> bool:
    item = db.get(DiagnosisItem, item_id)
    if item is None or not _valid_label(_item_course(db, item), label):
        return False
    row = db.scalars(select(DiagnosisLabel).where(DiagnosisLabel.item_id == item_id,
                                                  DiagnosisLabel.rater_id == rater.user_id)).first()
    if row is None:
        row = DiagnosisLabel(item_id=item_id, rater_id=rater.user_id)
        db.add(row)
    row.label, row.created_at = label, now()
    db.commit()
    return True


def set_agreed(db: DB, item_id: int, label: str) -> bool:
    item = db.get(DiagnosisItem, item_id)
    if item is None or not _valid_label(_item_course(db, item), label):
        return False
    item.agreed = label
    db.commit()
    return True


async def llm_labels(db: DB, limit: int = 50) -> dict:
    """The LLM-only baseline: the model names the misconception from the same information as a rater."""
    todo = list(db.scalars(select(DiagnosisItem).where(DiagnosisItem.llm_label.is_(None)).limit(limit)))
    failed = 0
    for item in todo:
        t = db.get(Turn, item.turn_id)
        p = db.get(Problem, t.problem_id)
        course = for_skill(p.skill_id)
        try:
            res = await llm.complete(*course.labelling_messages(prompt=p.prompt, reference=p.reference_solution,
                                                                answer=t.pattern))
        except llm.LLMError:
            failed += 1
            continue
        label = res.text.strip().strip("`'\". ").lower()
        item.llm_label = label if _valid_label(course, label) else UNKNOWN
    db.commit()
    return {"labelled": len(todo) - failed, "failed": failed}


def study1(db: DB) -> dict:
    items = list(db.scalars(select(DiagnosisItem).order_by(DiagnosisItem.item_id)))
    labels: dict[int, dict[int, str]] = defaultdict(dict)
    for x in db.scalars(select(DiagnosisLabel)):
        labels[x.item_id][x.rater_id] = x.label
    truth, engine, model, a, b, disputes = [], [], [], [], [], []
    for it in items:
        given = [labels[it.item_id][r] for r in sorted(labels[it.item_id])]
        if len(given) >= 2:
            a.append(given[0])
            b.append(given[1])
        final = it.agreed or (given[0] if len(given) >= 2 and len(set(given)) == 1 else None)
        if final is None:
            if len(given) >= 2:
                t = db.get(Turn, it.turn_id)
                disputes.append({"item_id": it.item_id, "pattern": t.pattern, "labels": given,
                                 "prompt": db.get(Problem, t.problem_id).prompt})
            continue
        truth.append(final)
        engine.append(db.scalar(select(DiagnosisRow.misconception_id).where(DiagnosisRow.turn_id == it.turn_id)) or UNKNOWN)
        model.append(it.llm_label)
    used = {_item_course(db, it).course for it in items} or {STUDY_COURSE}      # the labels of the courses in the set
    known = [m for c in sorted(used) for m in get(c).misconceptions]
    codes = [m.code for m in known]
    named = [t for t in truth if t != UNKNOWN]
    majority = min(sorted(set(named)), key=lambda c: -named.count(c)) if named else None
    out = {"items": len(items), "agreed": len(truth), "disputes": disputes, "kappa": cohens_kappa(a, b) if a else None,
           "double_labelled": len(a), "names": {m.code: m.name for m in known}, "gate": 0.8,
           "engine": classification_report(truth, engine, codes, UNKNOWN) if truth else None,
           "majority": {"label": majority, **classification_report(truth, [majority] * len(truth), codes, UNKNOWN)}
           if majority else None, "llm": None, "llm_missing": sum(m is None for m in model)}
    if truth and not out["llm_missing"]:
        out["llm"] = classification_report(truth, model, codes, UNKNOWN)
    return out


# ---------------------------------------------------------------- Study 2: is the targeted reply better?

async def make_pairs(db: DB, n: int, seed: Optional[int] = None) -> dict:
    """For n recorded wrong answers, write the reply that each version would give from the same history."""
    have = set(db.scalars(select(PolicyReply.turn_id)))
    todo = []
    for rows in logged_sessions(db).values():
        pv = db.get(PolicyVersion, rows[0][0].policy_version_id)
        cfg = klass_tutor.policy_config(pv)
        both = [replay_session(rows, cfg, c) for c in k.CONDITIONS]
        for i, (_, t, _, _, dx, _) in enumerate(rows):
            if t.kind == "attempt" and t.is_correct is False and t.turn_id not in have:
                todo.append((t, dx, pv, both[0][i], both[1][i]))
    rng = random.Random(seed) if seed is not None else random.SystemRandom()
    picked = rng.sample(todo, min(n, len(todo)))
    for t, dx, pv, *choices in picked:
        prob = db.get(Problem, t.problem_id)
        course = for_skill(prob.skill_id)
        before = list(db.scalars(select(Turn).where(Turn.session_id == t.session_id, Turn.turn_id <= t.turn_id)
                                 .order_by(Turn.turn_id)))
        res = course.check(t.pattern, problem_dict(prob)["tests"])
        for cond, c in zip(k.CONDITIONS, choices):
            target = course.misconception(c.target) if c.target else None
            focus = t.pattern[slice(*dx.focus)] if target and dx.focus else ""
            gen, _ = await klass_tutor.generate(
                prob, klass_tutor._transcript(before, prob), c, t.pattern,
                course.result_text(res), target, focus,
                (prob.hints or course.general_hints)[0], tuple({x.pattern for x in before if x.pattern}))
            db.add(PolicyReply(turn_id=t.turn_id, condition=cond, policy_version_id=pv.version_id, level=c.level,
                               action=c.action, target=c.target, message=gen.text, status=gen.status))
        db.commit()
    return {"added": len(picked), "turns": len(have) + len(picked)}


def next_reply(db: DB, rater: User) -> dict:
    """One reply at a time in a fixed random order. Nothing says which version wrote it, or what came next."""
    ids = list(db.scalars(select(PolicyReply.reply_id)))
    done = set(db.scalars(select(PolicyReplyRating.reply_id).where(PolicyReplyRating.rater_id == rater.user_id)))
    todo = sorted((i for i in ids if i not in done), key=lambda i: _order("s2", i))
    out = {"progress": {"rated": len(done), "total": len(ids)}, "item": None}
    if todo:
        r = db.get(PolicyReply, todo[0])
        t = db.get(Turn, r.turn_id)
        p = db.get(Problem, t.problem_id)
        before = db.scalars(select(Turn).where(Turn.session_id == t.session_id, Turn.problem_id == t.problem_id,
                                               Turn.turn_id < t.turn_id).order_by(Turn.turn_id))
        out["course"] = for_skill(p.skill_id).course
        out["item"] = {"reply_id": r.reply_id, "prompt": p.prompt, "reference": p.reference_solution,
                       "context": klass_tutor._transcript(list(before), p), "pattern": t.pattern,
                       "message": t.message, "reply": r.message}
    return out


def rate_reply(db: DB, rater: User, reply_id: int, rating: str, comment: Optional[str]) -> bool:
    if db.get(PolicyReply, reply_id) is None or rating not in RATING_VALUE:
        return False
    row = db.scalars(select(PolicyReplyRating).where(PolicyReplyRating.reply_id == reply_id,
                                                     PolicyReplyRating.rater_id == rater.user_id)).first()
    if row is None:
        row = PolicyReplyRating(reply_id=reply_id, rater_id=rater.user_id)
        db.add(row)
    row.rating, row.comment, row.created_at = rating, comment, now()
    db.commit()
    return True


def study2(db: DB) -> dict:
    """Paired result per turn (mean over raters), and weighted kappa between the first two raters."""
    replies = {r.reply_id: r for r in db.scalars(select(PolicyReply))}
    by_turn: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    by_rater: dict[int, dict[int, int]] = defaultdict(dict)
    counts = {c: Counter() for c in k.CONDITIONS}
    for x in db.scalars(select(PolicyReplyRating)):
        r, v = replies[x.reply_id], RATING_VALUE[x.rating]
        by_turn[r.turn_id][r.condition].append(v)
        by_rater[x.rater_id][x.reply_id] = v
        counts[r.condition][x.rating] += 1
    better = same = worse = 0
    for v in by_turn.values():
        if len(v) == 2:
            a, b = (sum(v[c]) / len(v[c]) for c in (k.DIAGNOSIS, k.STRUGGLE))
            better, same, worse = better + (a > b), same + (a == b), worse + (a < b)
    kappa, both = None, []
    if len(by_rater) >= 2:
        r1, r2 = sorted(by_rater)[:2]
        both = sorted(set(by_rater[r1]) & set(by_rater[r2]))
        kappa = weighted_kappa([by_rater[r1][i] for i in both], [by_rater[r2][i] for i in both], 3)
    return {"turns": len({r.turn_id for r in replies.values()}), "pairs_rated": better + same + worse,
            "diagnosis_better": better, "same": same, "diagnosis_worse": worse, "weighted_kappa": kappa,
            "double_rated": len(both), "ratings": {c: dict(v) for c, v in counts.items()}}
