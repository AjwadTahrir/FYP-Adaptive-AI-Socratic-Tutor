"""Seed the database. Idempotent, so it is safe to run on every start.

    python -m app.seed                  (from backend/; uses DATABASE_URL)
    python -m app.seed --update-tests   also replace the test strings of seeded problems
                                        with the ones in content.py (see update_tests)

- tutoring problems and test forms from content.py (matched by key)
- a frozen, active default policy version, if no version exists yet
- researcher and collaborator logins from RESEARCHER_* / COLLABORATOR_* env vars
"""
from __future__ import annotations

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app import content
from app.checker import matches_of
from app.auth import hash_password, verify_password
from app.config import settings
from app.course.base import CourseModule
from app.course.registry import COURSES
from app.learner.bkt import BktParams
from app.models import MisconceptionRow, PolicyVersion, Problem, Skill, User, now
from app.policy import engine as pe
from app.policy import klass


def seed_content(db: DB) -> int:
    """Insert tutoring problems and test items that are not there yet. Returns the number added."""
    existing = set(db.scalars(select(Problem.key)))
    added = 0
    for i, p in enumerate(content.TUTOR_PROBLEMS):
        if p["key"] in existing:
            continue
        db.add(Problem(key=p["key"], kind="tutor", topic=p["concept"], title=p["title"], prompt=p["prompt"],
                       answer_key={"tests": p["tests"]}, reference_solution=p["reference"], hints=p["hints"],
                       difficulty=p["difficulty"], sort_order=i + 1))
        added += 1
    for form, items in content.TEST_FORMS.items():
        for it in items:
            key = f"T{form}{it['item_no']}"
            if key in existing:
                continue
            if it["item_type"] == "write":
                ak, ref = {"tests": it["tests"]}, it["reference"]
            else:
                ak = {"pattern": it["pattern"], "options": it["options"],
                      "key": matches_of(it["pattern"], it["options"])}
                ref = it["pattern"]
            db.add(Problem(key=key, kind="test", form=form, item_no=it["item_no"], item_type=it["item_type"],
                           topic=it["concept"], prompt=it["prompt"], answer_key=ak, reference_solution=ref,
                           hints=[], sort_order=it["item_no"]))
            added += 1
    db.commit()
    return added


def _content_tests() -> dict[str, list]:
    out = {p["key"]: p["tests"] for p in content.TUTOR_PROBLEMS}
    for form, items in content.TEST_FORMS.items():
        out.update({f"T{form}{it['item_no']}": it["tests"] for it in items if it["item_type"] == "write"})
    return out


def update_tests(db: DB) -> list[str]:
    """Replace the hidden test strings of seeded problems with those in content.py.
    Never runs on start: it overwrites test strings edited in the researcher screen,
    and changing them after participants have started changes how answers are scored.
    Returns the keys that changed."""
    wanted = _content_tests()
    changed = []
    for prob in db.scalars(select(Problem).where(Problem.key.in_(wanted))):
        if (prob.answer_key or {}).get("tests") != wanted[prob.key]:
            prob.answer_key = {**(prob.answer_key or {}), "tests": wanted[prob.key]}
            changed.append(prob.key)
    db.commit()
    return sorted(changed)


def seed_policy(db: DB) -> PolicyVersion | None:
    """Create the default policy (report Section 3.3) as a frozen, active version 1 if none exists."""
    if db.scalars(select(PolicyVersion).where(PolicyVersion.design == "three_condition")).first() is not None:
        return None
    pv = PolicyVersion(weights=dict(pe.DEFAULT_WEIGHTS), lower_threshold=pe.DEFAULT_LOWER,
                       upper_threshold=pe.DEFAULT_UPPER, frozen=True, active=True, created_at=now(),
                       notes="Default policy from report Section 3.3 (seeded).")
    db.add(pv)
    db.commit()
    return pv


def seed_users(db: DB) -> list[str]:
    """Create the two logins from env vars; if one exists, its password is updated to the env value."""
    done = []
    for role, email, pw in (("researcher", settings.researcher_email, settings.researcher_password),
                            ("collaborator", settings.collaborator_email, settings.collaborator_password),
                            ("lecturer", settings.lecturer_email, settings.lecturer_password)):
        if not email or not pw:
            continue
        email = email.strip().lower()
        user = db.scalars(select(User).where(User.email == email)).first()
        if user is None:
            db.add(User(email=email, password_hash=hash_password(pw), role=role))
            done.append(f"created {role}")
        elif user.role != role or not verify_password(pw, user.password_hash):
            user.role, user.password_hash = role, hash_password(pw)
            done.append(f"updated {role}")
    db.commit()
    return done


# ---------------------------------------------------------------- Klass

SKILL_OF_TOPIC = {"character classes": "classes", "quantifiers": "quantifiers", "anchors": "anchors", "groups": "groups"}


def _seed_course(db: DB, course: CourseModule) -> int:
    added = 0
    for s in course.skills:                                 # lesson text is teaching content: kept in step with the code
        row = db.get(Skill, s.code) or Skill(skill_id=s.code)
        row.course, row.letter, row.name = course.course, s.letter, s.name
        row.summary, row.lesson, row.sort_order = s.summary, course.lessons[s.code], s.sort_order
        db.add(row)
    db.flush()
    for m in course.misconceptions:
        row = db.get(MisconceptionRow, m.code) or MisconceptionRow(misconception_id=m.code, active=True)
        row.skill_id, row.name, row.description = m.skill, m.name, m.description
        row.example, row.example_task = m.example, m.example_task
        db.add(row)
    have = {p.key: p for p in db.scalars(select(Problem))}
    names = {s.code: s.name for s in course.skills}
    for kind, group in (("practice", course.practice), ("check", course.checks)):
        for i, p in enumerate(group):
            if p["key"] in have:
                continue
            row = Problem(key=p["key"], kind=kind, skill_id=p["skill"], topic=names[p["skill"]], title=p["title"],
                          prompt=p["prompt"], answer_key={"tests": p["tests"]}, reference_solution=p["reference"],
                          hints=p["hints"], examples=p["examples"], expected=p["misconceptions"],
                          difficulty=i % 3 + 1, sort_order=i + 1,
                          check_for_id=have[p["source"]].problem_id if p["source"] else None)
            db.add(row)
            db.flush()
            have[p["key"]] = row
            added += 1
    for p in have.values():
        if p.kind == "test" and p.skill_id is None:
            p.skill_id = SKILL_OF_TOPIC.get(p.topic)
    return added


def seed_klass(db: DB) -> dict:
    """Skills, misconceptions, practice problems and check questions of every course, and the default Klass policy."""
    added = sum(_seed_course(db, c) for c in COURSES.values())
    policy = db.scalars(select(PolicyVersion).where(PolicyVersion.design == "klass")).first()
    if policy is None:
        cfg = klass.Config()
        db.add(PolicyVersion(design="klass", weights={"e": 1, "h": 1, "t": 1}, lower_threshold=cfg.lower,
                             upper_threshold=cfg.upper, uses_diagnosis=True, bkt=asdict(BktParams()), frozen=True,
                             active=True, created_at=now(),
                             notes="Default from report Sections 3.4 and 3.5. The learner model values are research "
                                   "assumptions, not estimates from data."))
    db.commit()
    return {"klass_problems_added": added, "klass_policy_created": policy is None}


def seed_all(db: DB) -> dict:
    return {"content_added": seed_content(db), "policy_created": seed_policy(db) is not None,
            "users": seed_users(db)}


if __name__ == "__main__":  # pragma: no cover
    from app import models  # noqa: F401
    from app.db import SessionLocal, engine
    from app.migrate import upgrade
    upgrade(engine)
    import sys
    with SessionLocal() as s:
        print(seed_all(s), seed_klass(s))
        if "--update-tests" in sys.argv[1:]:
            print({"tests_updated": update_tests(s)})
