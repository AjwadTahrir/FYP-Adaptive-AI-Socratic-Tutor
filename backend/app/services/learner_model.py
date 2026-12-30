"""Stores the learner model (report Section 4.4.2): one mastery estimate per skill and one history per
misconception. The rules are in app/learner. Every change is also written to learner_events.

The two state tables are a cache. rebuild() derives them again from the stored turns, diagnoses and
decisions, and tests check that both agree."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app.learner import history as hs
from app.learner.bkt import BktParams, update
from app.models import (Decision, DiagnosisRow, LearnerEvent, MisconceptionState, PolicyVersion, Problem, Session,
                        SkillState, Turn)
from app.policy.klass import TARGETED_HELP


def mastery(db: DB, pid: str, skill: str, k: BktParams) -> float:
    row = db.get(SkillState, (pid, skill))
    return row.p_known if row else k.initial


def record_answer(db: DB, pid: str, skill: str, turn: Turn, correct: bool, helped: bool, k: BktParams,
                  kind: str = "answer") -> None:
    row = db.get(SkillState, (pid, skill))
    if row is None:
        row = SkillState(participant_id=pid, skill_id=skill, p_known=k.initial, answers_seen=0)
        db.add(row)
    before = row.p_known
    row.p_known, row.answers_seen, row.updated_turn_id = update(before, correct, helped, k), row.answers_seen + 1, turn.turn_id
    db.add(LearnerEvent(turn_id=turn.turn_id, kind=kind, skill_id=skill, p_before=before, p_after=row.p_known))
    db.flush()


def get_history(db: DB, pid: str, code: Optional[str]) -> hs.History:
    row = db.get(MisconceptionState, (pid, code)) if code else None
    return hs.History(row.status, row.times_seen, row.last_help, row.recurrences) if row else hs.History()


def _save(db: DB, pid: str, code: str, turn: Turn, kind: str, old: hs.History, new: hs.History) -> None:
    row = db.get(MisconceptionState, (pid, code))
    if row is None:
        row = MisconceptionState(participant_id=pid, misconception_id=code)
        db.add(row)
    row.status, row.times_seen, row.last_help, row.recurrences = new.status, new.times_seen, new.last_help, new.recurrences
    row.updated_turn_id = turn.turn_id
    db.add(LearnerEvent(turn_id=turn.turn_id, kind=kind, misconception_id=code, status_before=old.status,
                        status_after=new.status))
    db.flush()


def record_seen(db: DB, pid: str, code: str, turn: Turn) -> None:
    old = get_history(db, pid, code)
    _save(db, pid, code, turn, "seen", old, hs.seen(old))


def record_help(db: DB, pid: str, code: str, action: str, turn: Turn) -> None:
    """Call only after targeted help was shown: a reply replaced by the fallback does not count."""
    old = get_history(db, pid, code)
    _save(db, pid, code, turn, "helped", old, hs.helped(old, action))


def codes_on_problem(db: DB, session_id: int, problem_id: int, before_turn: int) -> list[str]:
    return list(dict.fromkeys(db.scalars(
        select(DiagnosisRow.misconception_id).join(Turn, Turn.turn_id == DiagnosisRow.turn_id)
        .where(Turn.session_id == session_id, Turn.problem_id == problem_id, Turn.turn_id < before_turn,
               DiagnosisRow.misconception_id.is_not(None)).order_by(Turn.turn_id))))


def record_check_passed(db: DB, pid: str, session_id: int, source_problem_id: int, turn: Turn) -> None:
    """A passed check resolves the misconceptions that were diagnosed on the problem it follows."""
    for code in codes_on_problem(db, session_id, source_problem_id, turn.turn_id):
        old = get_history(db, pid, code)
        _save(db, pid, code, turn, "resolved", old, hs.resolved(old))


def rebuild(db: DB, pid: str) -> tuple[dict[str, float], dict[str, hs.History]]:
    """Derive the whole model again from the stored turns, without reading the state tables."""
    p: dict[str, float] = {}
    h: dict[str, hs.History] = {}
    rows = db.execute(select(Turn, Session, PolicyVersion.bkt, DiagnosisRow, Decision, Problem.check_for_id)
                      .join(Session, Session.session_id == Turn.session_id)
                      .outerjoin(PolicyVersion, PolicyVersion.version_id == Session.policy_version_id)
                      .outerjoin(DiagnosisRow, DiagnosisRow.turn_id == Turn.turn_id)
                      .outerjoin(Decision, Decision.turn_id == Turn.turn_id)
                      .outerjoin(Problem, Problem.problem_id == Turn.problem_id)
                      .where(Session.participant_id == pid, Session.skill_id.is_not(None), Turn.role == "learner")
                      .order_by(Turn.turn_id)).all()
    seen_on: dict[tuple[int, int], list[str]] = {}
    for turn, sess, bkt, dx, dec, source in rows:
        k = BktParams.of(bkt)
        if turn.is_correct is not None:
            p[sess.skill_id] = update(p.get(sess.skill_id, k.initial), turn.is_correct, bool(turn.help_used), k)
        if dx is not None and dx.misconception_id:
            h[dx.misconception_id] = hs.seen(h.get(dx.misconception_id, hs.History()))
            seen_on.setdefault((sess.session_id, turn.problem_id), []).append(dx.misconception_id)
        if turn.kind == "check" and turn.is_correct:
            for code in dict.fromkeys(seen_on.get((sess.session_id, source), [])):
                h[code] = hs.resolved(h[code])
        if dec is not None and dec.target and dec.action in TARGETED_HELP and dec.generation_status != "fallback":
            h[dec.target] = hs.helped(h[dec.target], dec.action)
    return p, h
