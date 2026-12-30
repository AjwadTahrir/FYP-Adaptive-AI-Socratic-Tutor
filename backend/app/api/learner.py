"""Learner API (report Table 4.30). Learners are identified by the
pseudonymous participant code in the X-Participant header."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DB

from app import auth
from app.auth import current_participant
from app.config import settings
from app.db import get_db
from app.models import Participant, Problem, Session, Skill, SurveyResponse, TestAttempt, Turn, WebcamWindow, now
from app.course.registry import COURSES, STUDY_COURSE, for_skill
from app.schemas import CheckIn, CodeIn, JoinIn, SkillIn, SurveyIn, TestIn, TurnBody, WebcamIn
from app.services import klass_study, klass_tutor, study, tutor

router = APIRouter()

MAX_WINDOW_MS = 60_000


def _check_code(code: str) -> str:
    """The study code joins the study, the class code joins ordinary use of the platform."""
    given = code.strip().upper()
    if given == settings.study_code.upper():
        return "study"
    if settings.class_code and settings.study_design == "klass" and given == settings.class_code.upper():
        return "open"
    raise HTTPException(403, "that study code is not valid")


def _run(fn, *args):
    try:
        return fn(*args)
    except tutor.TurnError as exc:
        raise HTTPException(exc.status, exc.detail)


# ---------------------------------------------------------------- participants

@router.post("/participants/check-code")
def check_code(body: CodeIn):
    return {"ok": True, "mode": _check_code(body.study_code)}


@router.post("/participants", status_code=201)
def join(body: JoinIn, db: DB = Depends(get_db)):
    mode = _check_code(body.study_code)
    if not body.consent:
        raise HTTPException(422, "consent is required to take part")
    # Two people joining at the same moment can read the same next seq; seq is unique,
    # so the second insert fails and is retried with the next number.
    for _ in range(5):
        seq = study.next_seq(db)
        p = Participant(participant_id=study.new_code(db), seq=seq, form_order=study.form_order_for(seq),
                        year_of_study=body.year_of_study, prior_experience=body.prior_experience.strip(),
                        learning_preference=body.learning_preference.strip(), webcam_consent=body.webcam_consent and settings.study_design != "klass",
                        consented_at=now(),
                        design=settings.study_design, mode=mode)
        db.add(p)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        return {"participant_id": p.participant_id, "stage": study.stage(db, p)}
    raise HTTPException(503, "too many people are joining at once, please try again")


@router.get("/participants/me")
def me(p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    st = study.stage(db, p)
    sess = study.latest_session(db, p)
    opens = study.delayed_opens_at(p)
    return {"participant_id": p.participant_id, "stage": st, "webcam_consent": p.webcam_consent,
            "design": p.design, "mode": p.mode,
            "session_id": sess.session_id if sess and sess.ended_at is None else None,
            "delayed_opens_at": opens.isoformat() if opens else None}


@router.delete("/participants/{participant_id}")
def withdraw(participant_id: str, x_participant: str = Header(default=""), authorization: str = Header(default=""),
             db: DB = Depends(get_db)):
    """The learner withdraws themselves (X-Participant), or the researcher removes them (Bearer token)."""
    pid = participant_id.strip().upper()
    if x_participant.strip().upper() != pid:
        if not authorization:
            raise HTTPException(401, "participant code or researcher login required")
        if auth.current_user(authorization, db).role != "researcher":
            raise HTTPException(403, "researcher only")
    if db.get(Participant, pid) is None:
        raise HTTPException(404, "unknown participant")
    study.withdraw(db, pid)
    return {"withdrawn": True}


# ---------------------------------------------------------------- tests

def _test_type(test_type: str) -> str:
    if test_type not in study.TEST_STAGE:
        raise HTTPException(404, "unknown test")
    return test_type


def _test_gate(db: DB, p: Participant, test_type: str) -> None:
    st = study.stage(db, p)
    if test_type in study.attempts(db, p):
        raise HTTPException(409, "this test has already been submitted")
    if st == "lesson":
        raise HTTPException(409, "complete the lesson first")
    if test_type == "delayed" and st == "waiting":
        raise HTTPException(403, f"the delayed test opens on {study.delayed_opens_at(p).isoformat()}")
    if st != study.TEST_STAGE[test_type]:
        raise HTTPException(409, f"not available yet (current stage: {st})")


@router.get("/tests/{test_type}")
def get_test(test_type: str, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    test_type = _test_type(test_type)
    _test_gate(db, p, test_type)
    items = study.test_items(db, study.form_for(p, test_type))
    return {"test_type": test_type, "items": [study.public_item(i) for i in items]}


@router.post("/tests/{test_type}/attempts", status_code=201)
def submit_test(test_type: str, body: TestIn, p: Participant = Depends(current_participant),
                db: DB = Depends(get_db)):
    test_type = _test_type(test_type)
    _test_gate(db, p, test_type)
    form = study.form_for(p, test_type)
    items = study.test_items(db, form)
    score, scored = study.score_test(items, body.answers)
    db.add(TestAttempt(participant_id=p.participant_id, test_type=test_type, form=form, score=score,
                       max_score=float(len(items)), answers=scored, submitted_at=now()))
    if test_type == "pre" and p.design == "klass":
        klass_study.allocate(db, p)              # the score plays no part in it
        for _ in range(8):
            try:
                db.commit()
                break
            except IntegrityError:               # another learner took this place, or sent the same test twice
                db.rollback()
                if "pre" in study.attempts(db, p):
                    raise HTTPException(409, "this test has already been submitted")
                db.add(TestAttempt(participant_id=p.participant_id, test_type=test_type, form=form, score=score,
                                   max_score=float(len(items)), answers=scored, submitted_at=now()))
                klass_study.allocate(db, p)
        else:
            raise HTTPException(503, "please send the test again")
    elif test_type == "pre":
        study.assign_condition(db, p, score)
    db.commit()
    # neither the score nor the condition is shown to the learner
    return {"submitted": True, "stage": study.stage(db, p)}


# ---------------------------------------------------------------- skills, lessons and progress

def _klass(p: Participant) -> None:
    if p.design != "klass":
        raise HTTPException(409, "this code belongs to the earlier version of the study")


def _lesson_open(db: DB, p: Participant, skill: str | None) -> Skill:
    _klass(p)
    row = db.get(Skill, skill) if skill else None
    if row is None:
        raise HTTPException(404, "unknown skill")
    if study.stage(db, p) not in klass_study.LESSONS_OPEN:
        raise HTTPException(409, "the lessons are closed at this point of the study")
    order = [s.skill_id for s in klass_study.skills(db)]
    if p.mode == "study" and skill not in order:
        raise HTTPException(404, "unknown skill")                     # the study is about one course
    if p.mode == "study" and study.stage(db, p) == "lesson":          # FR2-6: a fixed order during the study
        if not set(order[:order.index(skill)]) <= klass_study.lessons_done(db, p):
            raise HTTPException(409, "read the lessons in order: finish the one before this first")
    return row


def _course_code(p: Participant, course: str) -> str:
    if course not in COURSES or p.mode == "study" and course != STUDY_COURSE:
        raise HTTPException(404, "unknown course")
    return course


@router.get("/courses")
def list_courses():
    """The catalogue: names only, so it needs no login."""
    return [{"course": c.course, "title": c.title, "summary": c.summary,
             "skills": [{"skill": s.code, "name": s.name, "letter": s.letter} for s in c.skills]} for c in COURSES.values()]


@router.get("/skills")
def list_skills(course: str = STUDY_COURSE, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    _klass(p)
    return _run(klass_study.skill_map, db, p, _course_code(p, course))


@router.get("/skills/{skill}/lesson")
def get_lesson(skill: str, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    row = _lesson_open(db, p, skill)
    order = [s.skill_id for s in klass_study.skills(db, row.course)]
    ex = row.lesson["exercise"]
    return {"course": row.course, "skill": row.skill_id, "name": row.name, "number": order.index(skill) + 1, "of": len(order),
            "done": skill in klass_study.lessons_done(db, p),
            **row.lesson, "exercise": {**ex, "key": for_skill(skill).matches(ex["pattern"], ex["options"])}}


@router.get("/progress")
def get_progress(course: str = STUDY_COURSE, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    _klass(p)
    return _run(klass_study.progress, db, p, _course_code(p, course))


@router.post("/lesson/complete")
def complete_lesson(body: SkillIn = SkillIn(), p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    """The fixed lesson before the pre-test, identical for everyone (no condition is assigned yet)."""
    if p.design == "klass":
        _lesson_open(db, p, body.skill)
        klass_study.complete_lesson(db, p, body.skill)
    elif study.stage(db, p) == "lesson":
        study.complete_lesson(db, p)
    return {"stage": study.stage(db, p)}


# ---------------------------------------------------------------- tutoring sessions

def _own_session(db: DB, p: Participant, session_id: int) -> Session:
    sess = db.get(Session, session_id)
    if sess is None or sess.participant_id != p.participant_id:
        raise HTTPException(404, "unknown session")
    return sess


def _session_view(db: DB, sess: Session) -> dict:
    turns = list(db.scalars(select(Turn).where(Turn.session_id == sess.session_id).order_by(Turn.turn_id)))
    last = next((t for t in reversed(turns) if t.role == "tutor"), None)
    problem = db.get(Problem, sess.current_problem_id) if sess.current_problem_id else None
    return {"session_id": sess.session_id, "tutor_message": last.message if last else None,
            "history": tutor.history_view(db, turns, sess.current_problem_id),
            "checkin_due": sess.ended_at is None and tutor.checkin_due(turns),
            "problem": tutor.public_problem(db, problem), "webcam_enabled": sess.webcam_enabled,
            "ends_at": (tutor.aware(sess.started_at) + timedelta(minutes=settings.session_minutes)).isoformat(),
            "session_over": sess.ended_at is not None}


@router.post("/sessions", status_code=201)
def start_session(body: SkillIn = SkillIn(), p: Participant = Depends(current_participant),
                  db: DB = Depends(get_db)):
    if p.design == "klass":
        if not body.skill:
            raise HTTPException(422, "choose a skill")
        sess = _run(klass_study.start_or_resume, db, p, body.skill)
        return klass_tutor.view(db, sess, p)
    st = study.stage(db, p)
    if st == "lesson":
        raise HTTPException(409, "complete the lesson first")
    if st == "pretest":
        raise HTTPException(409, "complete the pre-test first")
    sess = study.latest_session(db, p)
    if sess is not None:
        if sess.ended_at is None:
            return _session_view(db, sess)          # resume after a reload
        raise HTTPException(409, "the tutoring session has already been completed")
    try:
        sess, _ = tutor.start_session(db, p)
    except tutor.TurnError as exc:
        raise HTTPException(exc.status, exc.detail)
    return _session_view(db, sess)


@router.post("/sessions/{session_id}/turns")
async def post_turn(session_id: int, body: TurnBody, p: Participant = Depends(current_participant),
                    db: DB = Depends(get_db)):
    sess = _own_session(db, p, session_id)
    lock = tutor.session_lock(session_id)
    if lock.locked():
        raise HTTPException(409, "the previous message is still being answered")
    async with lock:
        db.refresh(sess)                            # another request may have changed it meanwhile
        try:
            if sess.skill_id:
                klass_tutor.close_if_time_up(db, sess, p)
                return await klass_tutor.handle_turn(db, sess, p, tutor.TurnIn(**body.model_dump()))
            return await tutor.handle_turn(db, sess, p, tutor.TurnIn(**body.model_dump()))
        except tutor.TurnError as exc:
            raise HTTPException(exc.status, exc.detail)


def _klass_session(db: DB, p: Participant, session_id: int) -> Session:
    sess = _own_session(db, p, session_id)
    if not sess.skill_id:
        raise HTTPException(409, "this session has no check questions")
    klass_tutor.close_if_time_up(db, sess, p)
    return sess


@router.get("/sessions/{session_id}/check")
def get_check(session_id: int, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    return _run(klass_tutor.get_check, db, _klass_session(db, p, session_id))


@router.post("/sessions/{session_id}/check")
async def post_check(session_id: int, body: CheckIn, p: Participant = Depends(current_participant),
                     db: DB = Depends(get_db)):
    sess = _klass_session(db, p, session_id)
    async with tutor.session_lock(session_id):       # a double click waits, then finds the question answered
        db.refresh(sess)
        return _run(klass_tutor.submit_check, db, sess, p, tutor.TurnIn(kind="check", **body.model_dump()))


@router.post("/sessions/{session_id}/webcam", status_code=201)
def post_webcam(session_id: int, body: WebcamIn, p: Participant = Depends(current_participant),
                db: DB = Depends(get_db)):
    sess = _own_session(db, p, session_id)
    if not p.webcam_consent or not sess.webcam_enabled:
        raise HTTPException(409, "webcam is off for this session")
    if sess.ended_at is not None:
        raise HTTPException(409, "this session has ended")
    if not 0 < body.window_end - body.window_start <= MAX_WINDOW_MS:
        raise HTTPException(422, "window_end must be after window_start, at most 60 s later")
    db.add(WebcamWindow(session_id=sess.session_id, **body.model_dump()))
    db.commit()
    return {"ok": True}


@router.post("/sessions/{session_id}/webcam/off")
def webcam_off(session_id: int, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    """The one-click off switch. Later turns have no webcam signal (c is missing)."""
    sess = _own_session(db, p, session_id)
    sess.webcam_enabled = False
    db.commit()
    return {"webcam_enabled": False}


@router.post("/sessions/{session_id}/end")
def end_session(session_id: int, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    sess = _own_session(db, p, session_id)
    if sess.ended_at is None:
        sess.ended_at = now()
        db.commit()
    return {"session_over": True, "stage": study.stage(db, p)}


# ---------------------------------------------------------------- questionnaire

@router.get("/surveys/items")
def get_survey_items():
    return study.survey_items(settings.study_design)


@router.post("/surveys", status_code=201)
def submit_survey(body: SurveyIn, p: Participant = Depends(current_participant), db: DB = Depends(get_db)):
    st = study.stage(db, p)
    if st != "survey":
        raise HTTPException(409, f"not available (current stage: {st})")
    rows = [(r.instrument, r.item_no, r.value.strip()) for r in body.responses]
    err = study.validate_survey(rows, p.design)
    if err:
        raise HTTPException(422, err)
    for inst, no, val in rows:
        if val:
            db.add(SurveyResponse(participant_id=p.participant_id, instrument=inst, item_no=no, value=val))
    p.session1_completed_at = now()
    db.commit()
    opens = study.delayed_opens_at(p)
    return {"stage": study.stage(db, p), "participant_id": p.participant_id, "delayed_opens_at": opens.isoformat()}
