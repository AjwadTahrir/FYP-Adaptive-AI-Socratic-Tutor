"""Study flow outside the tutoring turns: stages, test scoring, condition
assignment and withdrawal. Test scores are stored here and never passed to the
tutor service or the policy (FR2-7)."""
from __future__ import annotations

import random
import secrets
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session as DB

from app import content
from app.course.registry import for_skill
from app.config import settings
from app.models import (Decision, DecisionRating, DiagnosisItem, DiagnosisLabel, DiagnosisRow, LearnerEvent,
                        LessonProgress, MisconceptionState, Participant, PolicyReply, PolicyReplyRating, Problem, Session,
                        Signal, SkillState, SurveyResponse,
                        TestAttempt, Turn, WebcamWindow, now)
from app.policy.engine import CONDITIONS
from app.services import klass_study
from app.services.tutor import aware, time_up
from app.stats import balanced_choice, stratum

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O or 1/I
_rng = random.SystemRandom()


def new_code(db: DB) -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
        if db.get(Participant, code) is None:
            return code


def next_seq(db: DB) -> int:
    return (db.scalar(select(func.max(Participant.seq))) or 0) + 1


def form_order_for(seq: int) -> str:
    return "".join(content.FORM_ORDERS[(seq - 1) % len(content.FORM_ORDERS)])


def form_for(p: Participant, test_type: str) -> str:
    return p.form_order[content.TEST_TYPES.index(test_type)]


def attempts(db: DB, p: Participant) -> dict[str, TestAttempt]:
    rows = db.scalars(select(TestAttempt).where(TestAttempt.participant_id == p.participant_id))
    return {a.test_type: a for a in rows}


def latest_session(db: DB, p: Participant) -> Optional[Session]:
    return db.scalars(select(Session).where(Session.participant_id == p.participant_id)
                      .order_by(Session.session_id.desc())).first()


def close_if_time_up(db: DB, sess: Optional[Session]) -> None:
    """A learner who leaves mid-session still has the session closed once time is up."""
    if sess is not None and sess.ended_at is None and time_up(sess):
        sess.ended_at = now()
        db.commit()


def delayed_opens_at(p: Participant) -> Optional[datetime]:
    if p.session1_completed_at is None:
        return None
    return aware(p.session1_completed_at) + timedelta(days=settings.delayed_days)


def stage(db: DB, p: Participant) -> str:
    """lesson -> pretest -> session -> posttest -> survey -> waiting -> delayed -> done

    A participant who has taken the pre-test or has a session is never sent back to the lesson."""
    if p.design == "klass":
        return klass_study.stage(db, p)
    done = attempts(db, p)
    sess = latest_session(db, p)
    if p.lesson_completed_at is None and "pre" not in done and sess is None:
        return "lesson"
    if "pre" not in done:
        return "pretest"
    close_if_time_up(db, sess)
    if sess is None or sess.ended_at is None:
        return "session"
    if "post" not in done:
        return "posttest"
    if p.session1_completed_at is None:
        return "survey"
    if "delayed" in done:
        return "done"
    return "delayed" if now() >= delayed_opens_at(p) else "waiting"


def complete_lesson(db: DB, p: Participant) -> None:
    """Record when the lesson was finished. Only the first time counts, even if two requests overlap."""
    db.execute(update(Participant).where(Participant.participant_id == p.participant_id,
                                         Participant.lesson_completed_at.is_(None))
               .values(lesson_completed_at=now()).execution_options(synchronize_session=False))
    db.commit()
    db.refresh(p)


# test type -> stage at which that test may be taken
TEST_STAGE = {"pre": "pretest", "post": "posttest", "delayed": "delayed"}


def test_items(db: DB, form: str) -> list[Problem]:
    return list(db.scalars(select(Problem).where(Problem.kind == "test", Problem.form == form,
                                                 Problem.active.is_(True))
                           .order_by(Problem.item_no)))


def public_item(p: Problem) -> dict:
    d = {"item_no": p.item_no, "item_type": p.item_type, "topic": p.topic, "prompt": p.prompt}
    if p.item_type == "predict":
        d["options"] = list(p.answer_key["options"])
    return d


def score_test(items: list[Problem], answers: dict) -> tuple[float, dict]:
    scored = {}
    for it in items:
        given = answers.get(it.item_no)
        if it.item_type == "write":
            ok = isinstance(given, str) and for_skill(it.skill_id).check(given, it.answer_key["tests"]).is_correct
        else:
            ok = isinstance(given, list) and set(given) == set(it.answer_key["key"] or [])
        scored[str(it.item_no)] = {"answer": given, "correct": bool(ok)}
    return float(sum(v["correct"] for v in scored.values())), scored


def assign_condition(db: DB, p: Participant, pretest_score: float) -> str:
    """Stratified balanced assignment: the condition with the fewest participants in the stratum."""
    s = stratum(pretest_score, settings.pretest_cut)
    rows = db.execute(select(Participant.condition, func.count()).where(Participant.stratum == s,
                      Participant.condition.is_not(None)).group_by(Participant.condition)).all()
    counts = {c: 0 for c in CONDITIONS}
    counts.update({c: n for c, n in rows if c in counts})
    p.stratum, p.condition = s, balanced_choice(counts, _rng)
    return p.condition


def withdraw(db: DB, participant_id: str) -> None:
    """Delete every row linked to a participant, child tables first (works without ON DELETE CASCADE)."""
    sess_ids = select(Session.session_id).where(Session.participant_id == participant_id)
    turn_ids = select(Turn.turn_id).where(Turn.session_id.in_(sess_ids))
    dec_ids = select(Decision.decision_id).where(Decision.turn_id.in_(turn_ids))
    for stmt in (
        delete(DiagnosisLabel).where(DiagnosisLabel.item_id.in_(
            select(DiagnosisItem.item_id).where(DiagnosisItem.turn_id.in_(turn_ids)))),
        delete(DiagnosisItem).where(DiagnosisItem.turn_id.in_(turn_ids)),
        delete(PolicyReplyRating).where(PolicyReplyRating.reply_id.in_(
            select(PolicyReply.reply_id).where(PolicyReply.turn_id.in_(turn_ids)))),
        delete(PolicyReply).where(PolicyReply.turn_id.in_(turn_ids)),
        delete(LearnerEvent).where(LearnerEvent.turn_id.in_(turn_ids)),
        delete(DiagnosisRow).where(DiagnosisRow.turn_id.in_(turn_ids)),
        delete(MisconceptionState).where(MisconceptionState.participant_id == participant_id),
        delete(SkillState).where(SkillState.participant_id == participant_id),
        delete(LessonProgress).where(LessonProgress.participant_id == participant_id),
        delete(DecisionRating).where(DecisionRating.decision_id.in_(dec_ids)),
        delete(Decision).where(Decision.turn_id.in_(turn_ids)),
        delete(Signal).where(Signal.turn_id.in_(turn_ids)),
        delete(Turn).where(Turn.session_id.in_(sess_ids)),
        delete(WebcamWindow).where(WebcamWindow.session_id.in_(sess_ids)),
        delete(Session).where(Session.participant_id == participant_id),
        delete(TestAttempt).where(TestAttempt.participant_id == participant_id),
        delete(SurveyResponse).where(SurveyResponse.participant_id == participant_id),
        delete(Participant).where(Participant.participant_id == participant_id),
    ):
        db.execute(stmt.execution_options(synchronize_session=False))
    db.commit()


# ---------------------------------------------------------------- surveys

LIKERT = {"SUS": len(content.SUS_ITEMS), "UES": len(content.UES_SF_ITEMS), "TRUST": len(content.TRUST_PRIVACY_ITEMS)}


def survey_items(design: str = "klass") -> dict:
    """Klass has no webcam, so its last trust item is not asked. The other items keep their numbers."""
    trust = content.TRUST_PRIVACY_ITEMS[:LIKERT["TRUST"] - (design == "klass")]
    return {
        "scale": {"min": 1, "max": 5, "labels": ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"]},
        "SUS": [{"item_no": i + 1, "text": t} for i, t in enumerate(content.SUS_ITEMS)],
        "UES": [{"item_no": i + 1, "subscale": it["subscale"], "text": it["text"]}
                for i, it in enumerate(content.UES_SF_ITEMS)],
        "TRUST": [{"item_no": i + 1, "text": t} for i, t in enumerate(trust)],
        "OPEN": [{"item_no": i + 1, "text": t} for i, t in enumerate(content.OPEN_QUESTIONS)],
    }


def validate_survey(responses: list[tuple[str, int, str]], design: str = "klass") -> Optional[str]:
    expected = {**LIKERT, "TRUST": LIKERT["TRUST"] - (design == "klass")}
    seen = set()
    for inst, no, val in responses:
        if (inst, no) in seen:
            return f"{inst} item {no} answered twice"
        seen.add((inst, no))
        if inst in LIKERT:
            if not 1 <= no <= expected[inst]:
                return f"unknown {inst} item {no}"
            if val not in {"1", "2", "3", "4", "5"}:
                return f"{inst} item {no} needs a value from 1 to 5"
        elif inst == "OPEN":
            if not 1 <= no <= len(content.OPEN_QUESTIONS):
                return f"unknown open question {no}"
        else:
            return f"unknown instrument {inst}"
    for inst, n in expected.items():
        missing = [i for i in range(1, n + 1) if (inst, i) not in seen]
        if missing:
            return f"{inst} items missing: {missing}"
    return None
