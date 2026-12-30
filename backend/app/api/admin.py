"""Admin API. The researcher can use everything; the pedagogy collaborator
only the decision review endpoints (next sample item, submit rating)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DB

from app import content
from app.auth import lecturer, researcher, reviewer
from app.config import settings
from app.course.base import CourseModule
from app.course.registry import for_skill
from app.db import get_db
from app.models import (Decision, DecisionRating, PolicyVersion, Problem, ProblemRevision, Skill, Turn, User,
                        now)
from app.policy import engine as pe
from app.schemas import PolicyIn, ProblemIn, RatingIn, ReplayIn, SampleIn
from app.services import admin as svc

router = APIRouter(prefix="/admin")


@router.get("/overview")
def overview(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return svc.overview(db)


@router.get("/participants")
def list_participants(_: User = Depends(researcher), db: DB = Depends(get_db)):
    """Withdrawing one uses DELETE /participants/{id} with the researcher's token."""
    return svc.participants(db)


# ---------------------------------------------------------------- problems

def _course(skill: str | None) -> CourseModule:
    try:
        return for_skill(skill or None)
    except LookupError:
        raise HTTPException(422, "choose a skill")


def _problem_out(p: Problem) -> dict:
    ak = p.answer_key or {}
    return {"problem_id": p.problem_id, "key": p.key, "kind": p.kind, "form": p.form, "item_no": p.item_no,
            "item_type": p.item_type, "topic": p.topic, "title": p.title, "prompt": p.prompt,
            "reference_solution": p.reference_solution, "tests": ak.get("tests", []),
            "options": ak.get("options", []), "key_matches": ak.get("key"), "hints": p.hints or [],
            "difficulty": p.difficulty, "sort_order": p.sort_order, "active": p.active, "skill": p.skill_id, "expected": p.expected or [],
            "examples": [e["text"] for e in p.examples or []], "check_for_id": p.check_for_id, "revision": p.revision}


CLASS_KINDS = ("practice", "check")


def _may_edit(user: User, *kinds: str) -> None:
    """Lecturers manage practice problems and check questions. The test forms belong to the study."""
    if user.role != "researcher" and any(k not in CLASS_KINDS for k in kinds):
        raise HTTPException(403, "researcher only")


def _apply_klass(p: Problem, body: ProblemIn, tests: list[dict], db: DB) -> None:
    skill = db.get(Skill, body.skill) if body.skill else None
    if skill is None:
        raise HTTPException(422, "choose a skill")
    course = _course(body.skill)
    known = {m.code for m in course.misconceptions}
    if set(body.expected) - known:
        raise HTTPException(422, "unknown misconception")
    match = {t["text"]: t["match"] for t in tests}
    if not body.examples or set(body.examples) - set(match):
        raise HTTPException(422, "choose at least one test string as a visible example")
    if len(set(body.examples)) == len(match):
        raise HTTPException(422, "keep at least one test string hidden")
    for r in course.coverage(body.reference_solution, tests):
        if r["code"] in body.expected and not r["rejected"]:
            fix = r["suggestion"]
            raise HTTPException(422, f"the wrong {course.wording.answer} {r['pattern']} passes every test string "
                                     f"({course.misconception(r['code']).name}). Add '{fix['text']}', which should "
                                     f"{'match' if fix['match'] else 'not match'}.")
    if body.kind == "check":
        source = db.get(Problem, body.check_for_id) if body.check_for_id else None
        if source is None or source.kind != "practice" or source.skill_id != body.skill:
            raise HTTPException(422, "a check question follows a practice problem of the same skill")
    p.skill_id, p.expected = body.skill, list(body.expected)
    p.examples = [{"text": x, "match": match[x]} for x in body.examples]
    p.check_for_id = body.check_for_id if body.kind == "check" else None


def _keep_revision(db: DB, p: Problem, user: User) -> None:
    """A problem that learners have answered keeps its earlier content (FR13-5)."""
    if db.scalar(select(func.count()).select_from(Turn).where(Turn.problem_id == p.problem_id)) or p.kind == "test":
        db.add(ProblemRevision(problem_id=p.problem_id, revision=p.revision or 1, content=_problem_out(p),
                               changed_by=user.user_id))
        p.revision = (p.revision or 1) + 1


def _apply(p: Problem, body: ProblemIn, db: DB) -> None:
    """Validate the item and copy it onto the row. A reference must pass its own tests."""
    is_predict = body.kind == "test" and body.item_type == "predict"
    course = _course(body.skill)
    if body.kind == "test" and (not body.form or not body.item_no or not body.item_type):
        raise HTTPException(422, "test items need form, item_no and item_type")
    if is_predict:
        if len(body.options) < 2:
            raise HTTPException(422, "predict items need at least two options")
        try:
            key = course.matches(body.reference_solution, body.options)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"{course.wording.answer} does not compile: {exc}")
        answer_key = {"pattern": body.reference_solution, "options": body.options, "key": key}
    else:
        tests = [t.model_dump() for t in body.tests]
        if not tests:
            raise HTTPException(422, "at least one test string is needed")
        if not any(t["match"] for t in tests) or all(t["match"] for t in tests):
            raise HTTPException(422, "include test strings that should match and ones that should not")
        chk = course.check(body.reference_solution, tests)
        if not chk.is_correct:
            why = chk.error or ", ".join(f"{t!r} (should {'match' if m else 'not match'})" for t, m in chk.failing)
            raise HTTPException(422, f"the reference solution fails its tests: {why}")
        answer_key = {"tests": tests}
        if body.kind in CLASS_KINDS:
            _apply_klass(p, body, tests, db)
    for f in ("key", "kind", "form", "item_no", "item_type", "topic", "title", "prompt", "reference_solution",
              "hints", "difficulty", "sort_order", "active"):
        setattr(p, f, getattr(body, f))
    p.answer_key = answer_key


@router.get("/problems")
def list_problems(kind: str | None = None, user: User = Depends(lecturer), db: DB = Depends(get_db)):
    q = select(Problem).order_by(Problem.kind.desc(), Problem.form, Problem.sort_order, Problem.problem_id)
    if kind:
        q = q.where(Problem.kind == kind)
    if user.role != "researcher":
        q = q.where(Problem.kind.in_(CLASS_KINDS))
    return [_problem_out(p) for p in db.scalars(q)]


@router.post("/problems", status_code=201)
def create_problem(body: ProblemIn, user: User = Depends(lecturer), db: DB = Depends(get_db)):
    _may_edit(user, body.kind)
    if db.scalars(select(Problem).where(Problem.key == body.key)).first():
        raise HTTPException(409, "a problem with this key exists")
    p = Problem(revision=1)
    _apply(p, body, db)
    db.add(p)
    db.commit()
    return _problem_out(p)


@router.put("/problems/{problem_id}")
def update_problem(problem_id: int, body: ProblemIn, user: User = Depends(lecturer), db: DB = Depends(get_db)):
    p = db.get(Problem, problem_id)
    if p is None:
        raise HTTPException(404, "unknown problem")
    _may_edit(user, p.kind, body.kind)
    if p.kind != body.kind:
        raise HTTPException(422, "the kind of a problem cannot change")
    clash = db.scalars(select(Problem).where(Problem.key == body.key, Problem.problem_id != problem_id)).first()
    if clash:
        raise HTTPException(409, "a problem with this key exists")
    _keep_revision(db, p, user)
    _apply(p, body, db)
    db.commit()
    return _problem_out(p)


@router.delete("/problems/{problem_id}")
def deactivate_problem(problem_id: int, user: User = Depends(lecturer), db: DB = Depends(get_db)):
    """Soft delete: logged turns keep pointing at the problem."""
    p = db.get(Problem, problem_id)
    if p is None:
        raise HTTPException(404, "unknown problem")
    _may_edit(user, p.kind)
    p.active = False
    db.commit()
    return _problem_out(p)


# ---------------------------------------------------------------- policies

def _policy(db: DB, version_id: int) -> PolicyVersion:
    pv = db.get(PolicyVersion, version_id)
    if pv is None:
        raise HTTPException(404, "unknown policy version")
    return pv


@router.get("/policies")
def list_policies(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return [svc.policy_out(p) for p in db.scalars(select(PolicyVersion).order_by(PolicyVersion.version_id))]


@router.post("/policies", status_code=201)
def create_policy(body: PolicyIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    unknown = set(body.weights) - set(pe.SIGNAL_KEYS)
    if unknown:
        raise HTTPException(422, f"unknown weights: {sorted(unknown)}")
    try:
        cfg = pe.PolicyConfig(weights=dict(body.weights), lower=body.lower, upper=body.upper)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    pv = PolicyVersion(weights=cfg.weights, lower_threshold=cfg.lower, upper_threshold=cfg.upper,
                       notes=body.notes, frozen=False, active=False, created_at=now())
    db.add(pv)
    db.commit()
    return svc.policy_out(pv)


@router.post("/policies/{version_id}/freeze")
def freeze_policy(version_id: int, _: User = Depends(researcher), db: DB = Depends(get_db)):
    pv = _policy(db, version_id)
    pv.frozen = True
    db.commit()
    return svc.policy_out(pv)


@router.post("/policies/{version_id}/activate")
def activate_policy(version_id: int, _: User = Depends(researcher), db: DB = Depends(get_db)):
    """Only a frozen version can go live, and only one is active at a time."""
    pv = _policy(db, version_id)
    if not pv.frozen:
        raise HTTPException(409, "freeze the version before activating it")
    for other in db.scalars(select(PolicyVersion).where(PolicyVersion.active.is_(True),
                                                         PolicyVersion.design == pv.design)):
        other.active = False
    pv.active = True
    db.commit()
    return svc.policy_out(pv)


@router.post("/policies/{version_id}/replay")
def replay_policy(version_id: int, body: ReplayIn = ReplayIn(), _: User = Depends(researcher),
                  db: DB = Depends(get_db)):
    if _policy(db, version_id).design == "klass":
        raise HTTPException(409, "use /admin/klass/policies for this version")
    return svc.replay(db, _policy(db, version_id), drop_webcam=body.drop_webcam, conditions=tuple(body.conditions))


# ---------------------------------------------------------------- decision review

@router.post("/decisions/sample")
def draw_sample(body: SampleIn = SampleIn(), _: User = Depends(researcher), db: DB = Depends(get_db)):
    return svc.draw_sample(db, body.n or settings.review_sample_size, body.seed)


@router.get("/decisions/sample")
def next_in_sample(user: User = Depends(reviewer), db: DB = Depends(get_db)):
    out = svc.next_for_rater(db, user)
    out["ratings"] = list(content.RATINGS)
    out["criteria"] = content.RATING_CRITERIA
    out["criterion_values"] = list(content.CRITERION_VALUES)
    return out


@router.post("/decisions/{decision_id}/ratings", status_code=201)
def rate(decision_id: int, body: RatingIn, user: User = Depends(reviewer), db: DB = Depends(get_db)):
    d = db.get(Decision, decision_id)
    if d is None or not d.in_review_sample:
        raise HTTPException(404, "decision is not in the review sample")
    keys = {c["key"] for c in content.RATING_CRITERIA}
    if set(body.criteria) != keys:
        raise HTTPException(422, f"rate every criterion: {sorted(keys)}")
    r = db.scalars(select(DecisionRating).where(DecisionRating.decision_id == decision_id,
                                                DecisionRating.rater_id == user.user_id)).first()
    if r is None:                                   # one rating per rater; resubmitting replaces it
        r = DecisionRating(decision_id=decision_id, rater_id=user.user_id)
        db.add(r)
    r.rating, r.criteria, r.comment, r.created_at = body.rating, dict(body.criteria), body.comment, now()
    db.commit()
    return {"rating_id": r.rating_id}


@router.get("/ratings/kappa")
def kappa(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return svc.kappa_report(db)


# ---------------------------------------------------------------- export

@router.get("/export")
def export(_: User = Depends(researcher), db: DB = Depends(get_db)):
    data = svc.export_zip(db)
    name = f"tutor-export-{now():%Y%m%d-%H%M}.zip"
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
