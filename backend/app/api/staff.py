"""Staff endpoints of the Klass platform (report Table 4.49)."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app.api.admin import _course
from app.auth import lecturer, researcher, reviewer
from app.db import get_db
from app.learner.bkt import BktParams
from app.models import PolicyVersion, User, now
from app.policy import klass as k
from app.schemas import AgreedIn, CollectIn, CoverageIn, KlassPolicyIn, KlassReplayIn, LabelIn, ReplyRatingIn
from app.services import admin as svc
from app.services import research, staff

router = APIRouter()


# ---------------------------------------------------------------- lecturer

@router.get("/lecturer/misconceptions")
def class_view(skill: Optional[str] = None, _: User = Depends(lecturer), db: DB = Depends(get_db)):
    return staff.class_view(db, skill)


@router.get("/lecturer/misconceptions/{code}")
def misconception(code: str, _: User = Depends(lecturer), db: DB = Depends(get_db)):
    out = staff.misconception_detail(db, code)
    if out is None:
        raise HTTPException(404, "unknown misconception")
    return out


@router.post("/admin/problems/check-strings")
def check_strings(body: CoverageIn, _: User = Depends(lecturer)):
    """Do the test strings accept the reference and reject likely wrong answers? Saves nothing."""
    course = _course(body.skill)
    tests = [t.model_dump() for t in body.tests]
    chk = course.check(body.reference_solution, tests)
    return {"reference_ok": chk.is_correct, "error": chk.error,
            "failing": [{"text": t, "should_match": m} for t, m in chk.failing],
            "patterns": [{**r, "name": course.misconception(r["code"]).name}
                         for r in course.coverage(body.reference_solution, tests)] if chk.is_correct else []}


# ---------------------------------------------------------------- researcher

@router.get("/admin/klass/overview")
def overview(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return research.overview(db)


@router.get("/admin/decisions")
def decisions(search: str = Query("", max_length=100), condition: str = "", skill: str = "", action: str = "",
              status: str = "", page: int = Query(1, ge=1), size: int = Query(25, ge=1, le=100),
              sort: Literal["newest", "oldest"] = "newest", _: User = Depends(researcher), db: DB = Depends(get_db)):
    return staff.decision_list(db, search=search, condition=condition, skill=skill, action=action, status=status,
                               page=page, size=size, sort=sort)


@router.get("/admin/decisions/{decision_id}/trace")
def trace(decision_id: int, _: User = Depends(researcher), db: DB = Depends(get_db)):
    out = staff.inspect_decision(db, decision_id)
    if out is None:
        raise HTTPException(404, "unknown decision")
    return out


@router.post("/admin/klass/policies", status_code=201)
def create_policy(body: KlassPolicyIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    try:
        k.Config(lower=body.lower, upper=body.upper)
        params = BktParams(**body.bkt)
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc))
    pv = PolicyVersion(design="klass", weights={"e": 1, "h": 1, "t": 1}, lower_threshold=body.lower,
                       upper_threshold=body.upper, uses_diagnosis=body.uses_diagnosis, bkt=params.__dict__,
                       notes=body.notes, frozen=False, active=False, created_at=now())
    db.add(pv)
    db.commit()
    return svc.policy_out(pv)


@router.post("/admin/klass/policies/{version_id}/replay")
def replay(version_id: int, body: KlassReplayIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    pv = db.scalars(select(PolicyVersion).where(PolicyVersion.version_id == version_id,
                                                PolicyVersion.design == "klass")).first()
    if pv is None:
        raise HTTPException(404, "unknown policy version")
    return research.replay(db, pv, body.use_diagnosis)


# ---------------------------------------------------------------- Study 1 and Study 2

@router.post("/admin/study1/collect")
def collect(body: CollectIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    return research.collect_answers(db, body.n, body.seed)


@router.get("/admin/study1/next")
def next_answer(user: User = Depends(reviewer), db: DB = Depends(get_db)):
    return research.next_answer(db, user)


@router.post("/admin/study1/items/{item_id}/label")
def label(item_id: int, body: LabelIn, user: User = Depends(reviewer), db: DB = Depends(get_db)):
    if not research.add_label(db, user, item_id, body.label):
        raise HTTPException(422, "unknown answer or label")
    return {"ok": True}


@router.post("/admin/study1/items/{item_id}/agreed")
def agreed(item_id: int, body: AgreedIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    if not research.set_agreed(db, item_id, body.label):
        raise HTTPException(422, "unknown answer or label")
    return {"ok": True}


@router.post("/admin/study1/llm-labels")
async def llm_labels(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return await research.llm_labels(db)


@router.get("/admin/study1/report")
def study1(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return research.study1(db)


@router.post("/admin/study2/pairs")
async def pairs(body: CollectIn, _: User = Depends(researcher), db: DB = Depends(get_db)):
    return await research.make_pairs(db, body.n, body.seed)


@router.get("/admin/study2/next")
def next_reply(user: User = Depends(reviewer), db: DB = Depends(get_db)):
    return research.next_reply(db, user)


@router.post("/admin/study2/replies/{reply_id}/rating")
def rate_reply(reply_id: int, body: ReplyRatingIn, user: User = Depends(reviewer), db: DB = Depends(get_db)):
    if not research.rate_reply(db, user, reply_id, body.rating, body.comment):
        raise HTTPException(404, "unknown reply")
    return {"ok": True}


@router.get("/admin/study2/report")
def study2(_: User = Depends(researcher), db: DB = Depends(get_db)):
    return research.study2(db)
