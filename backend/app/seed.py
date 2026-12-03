"""Load the content in content.py into the database. Idempotent: rows are matched by key."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session as DB

from app import content
from app.checker import matches_of
from app.models import Problem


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
