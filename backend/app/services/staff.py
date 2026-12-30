"""Lecturer class view and the decision inspector."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as DB

from app.course.registry import for_skill
from app.models import (Decision, DiagnosisRow, LearnerEvent, MisconceptionRow, MisconceptionState, PolicyVersion,
                        Problem, Session, Signal, Skill, SkillState, Turn)
from app.services.study import aware

MIN_GROUP = 5          # smaller groups are not shown: a count could point at one person


# ---------------------------------------------------------------- lecturer: totals only

def _hide(n: int) -> Optional[int]:
    return n if n == 0 or n >= MIN_GROUP else None


def class_view(db: DB, skill: Optional[str] = None) -> dict:
    practised = dict(db.execute(select(SkillState.skill_id, func.count()).group_by(SkillState.skill_id)).all())
    seen = dict(db.execute(select(MisconceptionState.misconception_id, func.count())
                           .group_by(MisconceptionState.misconception_id)).all())
    names = {s.skill_id: s for s in db.scalars(select(Skill).order_by(Skill.course, Skill.sort_order))}
    rows = []
    for m in db.scalars(select(MisconceptionRow).where(MisconceptionRow.active.is_(True))):
        if skill and m.skill_id != skill:
            continue
        of = practised.get(m.skill_id, 0)
        n = seen.get(m.misconception_id, 0)
        # a problem of one skill can show a mistake from another, so the base is never below the count
        rows.append({"code": m.misconception_id, "name": m.name, "skill": m.skill_id,
                     "skill_name": names[m.skill_id].name, "learners": _hide(n) if of >= MIN_GROUP else None,
                     "of": max(of, n) if of >= MIN_GROUP else None})
    rows.sort(key=lambda r: (-(r["learners"] or 0), r["learners"] is None, names[r["skill"]].course, names[r["skill"]].sort_order, r["name"]))
    return {"skills": [{"skill": s.skill_id, "name": s.name, "learners": _hide(practised.get(s.skill_id, 0))}
                       for s in names.values()], "misconceptions": rows, "min_group": MIN_GROUP}


def misconception_detail(db: DB, code: str) -> Optional[dict]:
    m = db.get(MisconceptionRow, code)
    if m is None:
        return None
    states = list(db.scalars(select(MisconceptionState).where(MisconceptionState.misconception_id == code)))
    passed = set(db.scalars(select(Session.participant_id).join(Turn, Turn.session_id == Session.session_id)
                            .join(LearnerEvent, LearnerEvent.turn_id == Turn.turn_id)
                            .where(LearnerEvent.misconception_id == code, LearnerEvent.kind == "resolved")))
    returned = set(db.scalars(select(Session.participant_id).join(Turn, Turn.session_id == Session.session_id)
                              .join(LearnerEvent, LearnerEvent.turn_id == Turn.turn_id)
                              .where(LearnerEvent.misconception_id == code, LearnerEvent.status_after == "returned",
                                     LearnerEvent.kind == "seen")))
    linked = [{"problem_id": p.problem_id, "title": p.title, "kind": p.kind}
              for p in db.scalars(select(Problem).where(Problem.kind.in_(("practice", "check")), Problem.active.is_(True))
                                  .order_by(Problem.kind.desc(), Problem.sort_order)) if code in (p.expected or [])]
    enough = len(states) >= MIN_GROUP
    return {"code": code, "course": for_skill(m.skill_id).course, "name": m.name, "skill": m.skill_id, "description": m.description, "example": m.example,
            "example_task": m.example_task, "problems": linked, "learners": len(states) if enough else None,
            "passed_check": _hide(len(passed)) if enough else None,
            "returned": _hide(len(returned)) if enough else None, "min_group": MIN_GROUP}


# ---------------------------------------------------------------- decision inspector (researcher)

def decision_list(db: DB, *, search: str = "", condition: str = "", skill: str = "", action: str = "",
                  status: str = "", page: int = 1, size: int = 25, sort: str = "newest") -> dict:
    q = (select(Decision, Turn, Session, Problem.title, DiagnosisRow)
         .join(Turn, Turn.turn_id == Decision.turn_id).join(Session, Session.session_id == Turn.session_id)
         .outerjoin(Problem, Problem.problem_id == Turn.problem_id)
         .outerjoin(DiagnosisRow, DiagnosisRow.turn_id == Turn.turn_id).where(Session.skill_id.is_not(None)))
    if search:
        s = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        q = q.where(or_(Session.participant_id.ilike(f"%{s}%", escape="\\"), Turn.pattern.ilike(f"%{s}%", escape="\\")))
    for col, v in ((Session.condition, condition), (Session.skill_id, skill), (Decision.action, action),
                   (Decision.generation_status, status)):
        if v:
            q = q.where(col == v)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    order = Decision.decision_id.asc() if sort == "oldest" else Decision.decision_id.desc()
    rows = db.execute(q.order_by(order).limit(size).offset((page - 1) * size)).all()
    return {"total": total, "page": page, "size": size, "items": [
        {"decision_id": d.decision_id, "participant_id": s.participant_id, "condition": s.condition,
         "skill": s.skill_id, "problem": title, "kind": t.kind, "pattern": t.pattern, "is_correct": t.is_correct,
         "diagnosis": dx.misconception_id or "unknown" if dx else None, "level": d.support_level, "action": d.action,
         "status": d.generation_status, "at": aware(t.created_at).isoformat()} for d, t, s, title, dx in rows]}


def inspect_decision(db: DB, decision_id: int) -> Optional[dict]:
    """Everything behind one response, in the order in which it was worked out."""
    d = db.get(Decision, decision_id)
    if d is None:
        return None
    t = db.get(Turn, d.turn_id)
    s, prob = db.get(Session, t.session_id), db.get(Problem, t.problem_id)
    sig, pv = db.get(Signal, t.turn_id), db.get(PolicyVersion, d.policy_version_id) if d.policy_version_id else None
    names = {m.misconception_id: m.name for m in db.scalars(select(MisconceptionRow))}
    dx = db.scalars(select(DiagnosisRow).where(DiagnosisRow.turn_id == t.turn_id)).first()
    source = dx
    if source is None:                                   # a hint refers to the latest wrong answer on the problem
        source = db.scalars(select(DiagnosisRow).join(Turn, Turn.turn_id == DiagnosisRow.turn_id)
                            .where(Turn.session_id == t.session_id, Turn.problem_id == t.problem_id,
                                   Turn.turn_id < t.turn_id).order_by(Turn.turn_id.desc())).first()
    events = list(db.scalars(select(LearnerEvent).where(LearnerEvent.turn_id == t.turn_id).order_by(LearnerEvent.event_id)))
    around = list(db.scalars(select(Decision.decision_id).join(Turn, Turn.turn_id == Decision.turn_id)
                             .where(Turn.session_id == t.session_id).order_by(Decision.decision_id)))
    i = around.index(decision_id)
    reply = db.get(Turn, d.reply_turn_id) if d.reply_turn_id else None
    last = t if t.pattern else db.scalars(select(Turn).where(
        Turn.session_id == t.session_id, Turn.problem_id == t.problem_id, Turn.pattern.is_not(None),
        Turn.turn_id < t.turn_id).order_by(Turn.turn_id.desc())).first()
    tests = (prob.answer_key or {}).get("tests", [])
    results = []
    if last is not None:
        for x in tests:
            ok = for_skill(prob.skill_id).check(last.pattern, [x])
            results.append({"text": x["text"], "should_match": x["match"], "as_expected": ok.is_correct})
    return {
        "decision_id": d.decision_id, "course": for_skill(prob.skill_id).course, "previous": around[i - 1] if i else None,
        "next": around[i + 1] if i + 1 < len(around) else None, "position": i + 1, "of": len(around),
        "session": {"session_id": s.session_id, "participant_id": s.participant_id, "condition": s.condition,
                    "skill": s.skill_id, "at": aware(t.created_at).isoformat()},
        "problem": {"title": prob.title, "prompt": prob.prompt, "reference": prob.reference_solution,
                    "revision_then": t.problem_revision, "revision_now": prob.revision},
        "learner": {"kind": t.kind, "pattern": t.pattern, "latest_pattern": last.pattern if last else None,
                    "message": t.message, "is_correct": t.is_correct, "help_used": t.help_used,
                    "response_time_ms": t.response_time_ms, "reasoning_level": t.reasoning_level, "tests": results},
        "signals": None if sig is None else {
            "errors": sig.errors_norm, "hints": sig.hints_norm, "time": sig.rt_norm, "score": sig.struggle_score,
            "consecutive_errors": sig.consecutive_errors, "stuck": sig.self_report == "stuck",
            "new_problem": sig.new_problem, "reasoning_source": sig.quality_source},
        "diagnosis": None if source is None else {
            "from_this_answer": source is dx, "code": source.misconception_id, "name": names.get(source.misconception_id),
            "repair": source.repair, "focus": source.focus, "level": source.level, "edits_tried": source.edits_tried,
            "reason": source.reason, "working": source.working, "time_ms": source.time_ms,
            "engine_version": source.engine_version, "used_by_policy": d.target is not None},
        "learner_model": [{"kind": e.kind, "p_before": e.p_before, "p_after": e.p_after,
                           "misconception": names.get(e.misconception_id), "status_before": e.status_before,
                           "status_after": e.status_after} for e in events],
        "policy": {"version_id": d.policy_version_id, "lower": pv.lower_threshold if pv else None,
                   "upper": pv.upper_threshold if pv else None, "uses_diagnosis": pv.uses_diagnosis if pv else None,
                   "suggested": d.suggested_level, "level": d.support_level, "level_reason": d.reason,
                   "target": names.get(d.target), "target_status": d.target_status, "action": d.action,
                   "basis": d.basis},
        "generation": {"status": d.generation_status, "model": d.llm_model, "latency_ms": d.latency_ms,
                       "drafts": d.drafts or [], "delivered": reply.message if reply else None,
                       "annotation": d.annotation},
    }

