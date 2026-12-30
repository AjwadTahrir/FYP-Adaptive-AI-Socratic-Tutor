"""Study flow of the revised design: stages, allocation, skill map and progress (report Sections 3.6 and 4.3)."""
from __future__ import annotations

import random
from itertools import combinations
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DB

from app.course.registry import STUDY_COURSE, for_skill, get
from app.learner.bkt import BktParams
from app.models import (LessonProgress, MisconceptionState, Participant, Problem, Session, Skill, SkillState, Turn, now)
from app.policy import klass as k
from app.services import klass_tutor
from app.services.tutor import TurnError

ALLOCATIONS = tuple("".join(c) for c in combinations("ABCD", 2))     # AB AC AD BC BD CD
_rng = random.SystemRandom()
LESSONS_OPEN = ("lesson", "session", "survey", "done", "open")        # closed around the tests and in the waiting week


def skills(db: DB, course: str = STUDY_COURSE) -> list[Skill]:
    """The skills of one course. The study follows its own course, however many others there are."""
    return list(db.scalars(select(Skill).where(Skill.course == course).order_by(Skill.sort_order)))


def lessons_done(db: DB, p: Participant) -> set[str]:
    return set(db.scalars(select(LessonProgress.skill_id).where(LessonProgress.participant_id == p.participant_id)))


def sessions(db: DB, p: Participant) -> list[Session]:
    rows = list(db.scalars(select(Session).where(Session.participant_id == p.participant_id,
                                                 Session.skill_id.is_not(None)).order_by(Session.session_id)))
    for s in rows:
        klass_tutor.close_if_time_up(db, s, p)
    return rows


def stage(db: DB, p: Participant) -> str:
    """lesson -> pretest -> session (four skills) -> posttest -> survey -> waiting -> delayed -> done"""
    from app.services import study
    if p.mode == "open":
        return "open"
    done = study.attempts(db, p)
    if "pre" not in done:
        return "pretest" if {s.skill_id for s in skills(db)} <= lessons_done(db, p) else "lesson"
    if next_study_skill(db, p) is not None:
        return "session"
    if "post" not in done:
        return "posttest"
    if p.session1_completed_at is None:
        return "survey"
    if "delayed" in done:
        return "done"
    return "delayed" if now() >= study.delayed_opens_at(p) else "waiting"


def next_study_skill(db: DB, p: Participant) -> Optional[str]:
    """In the study every learner practises the skills in the same fixed order."""
    ended = {s.skill_id for s in sessions(db, p) if s.ended_at is not None}
    return next((s.skill_id for s in skills(db) if s.skill_id not in ended), None)


def complete_lesson(db: DB, p: Participant, skill: str) -> None:
    if db.get(LessonProgress, (p.participant_id, skill)) is None:
        db.add(LessonProgress(participant_id=p.participant_id, skill_id=skill))
        try:
            db.commit()
        except IntegrityError:                    # a double click
            db.rollback()
    if p.lesson_completed_at is None and {s.skill_id for s in skills(db, for_skill(skill).course)} <= lessons_done(db, p):
        p.lesson_completed_at = now()
        db.commit()


# ---------------------------------------------------------------- allocation

def allocate(db: DB, p: Participant, rng=_rng) -> str:
    """Complete randomised blocks of six (Table 3.4): each block holds every pair of skills once, in random
    order. The caller commits. The unique index stops two learners from taking the same place."""
    if p.skill_allocation:
        return p.skill_allocation
    rows = db.execute(select(Participant.allocation_block, Participant.skill_allocation)
                      .where(Participant.allocation_block.is_not(None))).all()
    used: dict[int, set[str]] = {}
    for block, a in rows:
        used.setdefault(block, set()).add(a)
    block = 1
    while len(used.get(block, ())) >= len(ALLOCATIONS):
        block += 1
    p.allocation_block = block
    p.skill_allocation = rng.choice([a for a in ALLOCATIONS if a not in used.get(block, set())])
    return p.skill_allocation


def condition_for(db: DB, p: Participant, skill: Skill) -> str:
    if p.mode == "open":
        return k.DIAGNOSIS
    if not p.skill_allocation:
        raise TurnError(409, "complete the pre-test first")
    return k.DIAGNOSIS if skill.letter in p.skill_allocation else k.STRUGGLE


def start_or_resume(db: DB, p: Participant, skill_id: str) -> Session:
    skill = db.get(Skill, skill_id)
    if skill is None:
        raise TurnError(404, "unknown skill")
    current = [s for s in sessions(db, p) if s.skill_id == skill_id]
    if current and current[-1].ended_at is None:
        return current[-1]
    if p.mode == "study":
        st = stage(db, p)
        if st != "session":
            raise TurnError(409, f"practice is not open (current stage: {st})")
        if skill_id != next_study_skill(db, p):
            raise TurnError(409, "the skills are practised in a fixed order")
    elif skill_id not in lessons_done(db, p):
        raise TurnError(409, "read the lesson first")
    return klass_tutor.start_session(db, p, skill_id, condition_for(db, p, skill))


# ---------------------------------------------------------------- skill map and progress

def _outcomes(db: DB, p: Participant) -> dict[int, dict]:
    """Per practice problem: solved alone, solved with help, and the check that followed."""
    out: dict[int, dict] = {}
    rows = db.execute(select(Turn, Problem).join(Session, Session.session_id == Turn.session_id)
                      .join(Problem, Problem.problem_id == Turn.problem_id)
                      .where(Session.participant_id == p.participant_id, Session.skill_id.is_not(None),
                             Turn.is_correct.is_not(None)).order_by(Turn.turn_id)).all()
    for t, prob in rows:
        key = prob.check_for_id if t.kind == "check" else prob.problem_id
        o = out.setdefault(key, {"skill": prob.skill_id, "solved": False, "helped": False, "check": None})
        if t.kind == "check":
            o["check"] = t.is_correct
        elif t.is_correct and not o["solved"]:
            o["solved"], o["helped"] = True, bool(t.help_used)
    return out


def skill_map(db: DB, p: Participant, course: str = STUDY_COURSE) -> dict:
    """Labels come from the learner model. The estimate itself is never sent to the learner."""
    st = stage(db, p)
    lessons, sess = lessons_done(db, p), sessions(db, p)
    ready = BktParams.of(klass_tutor.active_policy(db).bkt).ready
    outcomes = _outcomes(db, p)
    rows = []
    for s in skills(db, course):
        state = db.get(SkillState, (p.participant_id, s.skill_id))
        mine = [x for x in sess if x.skill_id == s.skill_id]
        solved = [o for o in outcomes.values() if o["skill"] == s.skill_id and o["solved"]]
        rows.append({"skill": s.skill_id, "name": s.name, "summary": s.summary, "minutes": s.lesson.get("minutes"),
                     "status": "not_started" if state is None else "ready" if state.p_known >= ready else "practising",
                     "lesson_done": s.skill_id in lessons,
                     "practice": "open" if mine and mine[-1].ended_at is None else "done" if mine else "none",
                     "solved": len(solved), "solved_alone": sum(not o["helped"] or o["check"] is True for o in solved),
                     "problems": len(klass_tutor.practice_problems(db, s.skill_id))})
    return {"stage": st, "mode": p.mode, "course": {"course": course, "title": get(course).title}, "skills": rows, "next": _next_step(db, p, st, rows)}


def _next_step(db: DB, p: Participant, st: str, rows: list[dict]) -> Optional[dict]:
    """The continue action. In the study it follows the fixed order and gives no personal suggestion (FR2-6)."""
    by = {r["skill"]: r for r in rows}
    if st == "lesson":
        return {"kind": "lesson", "skill": next(r["skill"] for r in rows if not r["lesson_done"]), "reason": None}
    if st == "session":
        s = next_study_skill(db, p)
        return {"kind": "practice", "skill": s, "reason": None, "resume": by[s]["practice"] == "open"}
    if st != "open":
        return {"kind": st, "skill": None, "reason": None}
    for r in rows:
        if r["practice"] == "open":
            return {"kind": "practice", "skill": r["skill"], "resume": True, "reason": "You left a problem open here."}
    for r in rows:
        if r["lesson_done"] and r["practice"] == "none":
            return {"kind": "practice", "skill": r["skill"], "resume": False, "reason": "You have read the lesson. Practice comes next."}
        if not r["lesson_done"]:
            return {"kind": "lesson", "skill": r["skill"], "reason": "Each skill builds on the ones before it."}
    todo = [r for r in rows if r["status"] != "ready"]
    if todo:
        return {"kind": "practice", "skill": todo[0]["skill"], "resume": False,
                "reason": "A few more problems on your own would settle this one."}
    return None


def progress(db: DB, p: Participant, course: str = STUDY_COURSE) -> dict:
    """Facts about finished work. In the study the list of ideas is left out: it comes from the diagnosis,
    and showing it would give diagnostic information to a learner in the struggle-only version."""
    out = {"course": course, "skills": [], "ideas": None}
    outcomes = _outcomes(db, p)
    titles = {x.problem_id: x.title for x in db.scalars(select(Problem).where(Problem.kind == "practice"))}
    for r in skill_map(db, p, course)["skills"]:
        items = [{"title": titles.get(pid), "solved": o["solved"],
                  "alone": o["solved"] and (not o["helped"] or o["check"] is True), "after_help": o["helped"]}
                 for pid, o in outcomes.items() if o["skill"] == r["skill"]]
        out["skills"].append({**r, "items": items})
    if p.mode == "open":
        known = {m.code: m for m in get(course).misconceptions}
        out["ideas"] = [{"skill": known[m.misconception_id].skill, "idea": known[m.misconception_id].idea,
                         "settled": m.status == "resolved"}
                        for m in db.scalars(select(MisconceptionState).where(
                            MisconceptionState.participant_id == p.participant_id)) if m.misconception_id in known]
    return out


def allocation_table(db: DB) -> dict:
    rows = db.execute(select(Participant.skill_allocation, func.count()).where(Participant.skill_allocation.is_not(None))
                      .group_by(Participant.skill_allocation)).all()
    counts = {a: 0 for a in ALLOCATIONS} | dict(rows)
    return {"allocations": counts, "skill_names": {s.letter: s.name for s in skills(db)},
            "per_skill": {L: {k.DIAGNOSIS: sum(n for a, n in counts.items() if L in a),
                              k.STRUGGLE: sum(n for a, n in counts.items() if L not in a)} for L in "ABCD"}}
