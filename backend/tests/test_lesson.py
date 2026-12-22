"""The fixed lesson between the pre-test and the tutoring session."""
import json
import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

from app import content
from app.db import Base, add_missing_columns
from app.models import Participant, Session
from tests.test_api_learner import H, answers, finish_lesson, join, stage

EXAMPLES = json.loads((Path(__file__).resolve().parents[2] / "frontend" / "src" / "learner" / "lessonExamples.json")
                      .read_text(encoding="utf-8"))
ROWS = [row for rows in EXAMPLES.values() for row in rows]


def _after_pretest(client):
    code = join(client)
    r = client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A")})
    assert r.status_code == 201
    return code


# ---------------------------------------------------------------- flow

def test_lesson_comes_between_pretest_and_session(client, factory):
    code = _after_pretest(client)
    assert stage(client, code) == "lesson"
    r = client.post("/sessions", headers=H(code))
    assert r.status_code == 409 and "lesson" in r.json()["detail"]
    with factory() as s:
        assert s.query(Session).count() == 0            # so the session timer has not started
    finish_lesson(client, code)
    assert stage(client, code) == "session"
    assert client.post("/sessions", headers=H(code)).status_code == 201
    with factory() as s:
        assert s.query(Session).one().started_at >= s.get(Participant, code).lesson_completed_at


def test_lesson_refused_before_pretest(client, factory):
    code = join(client)
    r = client.post("/lesson/complete", headers=H(code))
    assert r.status_code == 409 and "pre-test" in r.json()["detail"]
    assert client.post("/lesson/complete", headers=H("NOPE")).status_code == 401
    with factory() as s:
        assert s.get(Participant, code).lesson_completed_at is None


def test_second_completion_keeps_the_first_time(client, factory):
    code = _after_pretest(client)
    finish_lesson(client, code)
    with factory() as s:
        first = s.get(Participant, code).lesson_completed_at
    assert first is not None
    finish_lesson(client, code)
    sid = client.post("/sessions", headers=H(code)).json()["session_id"]
    client.post(f"/sessions/{sid}/end", headers=H(code))
    assert client.post("/lesson/complete", headers=H(code)).json() == {"stage": "posttest"}
    with factory() as s:
        assert s.get(Participant, code).lesson_completed_at == first


def test_overlapping_completion_keeps_the_first_time(client, factory):
    """Two requests that both saw the stage 'lesson': the later write must not win."""
    from app.services import study
    code = _after_pretest(client)
    with factory() as a, factory() as b:
        pa, pb = a.get(Participant, code), b.get(Participant, code)
        study.complete_lesson(a, pa)
        study.complete_lesson(b, pb)
        assert pb.lesson_completed_at == pa.lesson_completed_at


def test_participant_with_a_session_is_not_sent_back(client, factory):
    """Someone who started tutoring before the lesson existed has a session but no lesson time."""
    code = _after_pretest(client)
    finish_lesson(client, code)
    sid = client.post("/sessions", headers=H(code)).json()["session_id"]
    with factory() as s:
        s.get(Participant, code).lesson_completed_at = None
        s.commit()
    assert stage(client, code) == "session"
    assert client.post("/sessions", headers=H(code)).json()["session_id"] == sid
    client.post(f"/sessions/{sid}/end", headers=H(code))
    assert stage(client, code) == "posttest"


# ---------------------------------------------------------------- existing databases

def test_missing_column_is_added_without_losing_rows(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    Base.metadata.create_all(engine)
    with engine.begin() as c:                               # a database from before the lesson
        c.execute(text("ALTER TABLE participants DROP COLUMN lesson_completed_at"))
        c.execute(text("INSERT INTO participants (participant_id, seq, form_order, webcam_consent, consented_at) "
                       "VALUES ('OLD1', 1, 'ABC', 0, '2026-12-01 10:00:00'), ('OLD2', 2, 'BCA', 1, '2026-12-02 10:00:00')"))
        before = c.execute(text("SELECT * FROM participants ORDER BY seq")).mappings().all()
    assert "lesson_completed_at" not in before[0]
    assert add_missing_columns(engine) == ["participants.lesson_completed_at"]
    assert add_missing_columns(engine) == []                # safe on every start
    assert "lesson_completed_at" in {c["name"] for c in inspect(engine).get_columns("participants")}
    with engine.begin() as c:
        after = c.execute(text("SELECT * FROM participants ORDER BY seq")).mappings().all()
    assert [dict(r) for r in after] == [{**r, "lesson_completed_at": None} for r in before]
    engine.dispose()


# ---------------------------------------------------------------- examples

@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["pattern"])
def test_examples_are_true(row):
    assert row["matches"] and row["not_matches"]
    for s in row["matches"]:
        assert re.search(row["pattern"], s), s
    for s in row["not_matches"]:
        assert not re.search(row["pattern"], s), s


def test_lesson_reuses_nothing_from_the_problems_or_test_forms():
    items = [it for form in content.TEST_FORMS.values() for it in form]
    patterns = {p["reference"] for p in content.TUTOR_PROBLEMS} | {it.get("reference") or it["pattern"] for it in items}
    strings = {t["text"] for p in content.TUTOR_PROBLEMS + items for t in p.get("tests", [])}
    strings |= {o for it in items for o in it.get("options", [])}
    assert not {r["pattern"] for r in ROWS} & patterns
    assert not {s for r in ROWS for s in r["matches"] + r["not_matches"]} & strings
