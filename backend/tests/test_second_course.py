"""The platform with a second course (report Section 4.5: only a new course module is needed)."""
import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app import checker
from app.course import registry
from app.course.regex import RegexCourse
from app.models import Decision, DiagnosisItem, DiagnosisRow, User
from app.seed import seed_klass
from app.services import research, staff
from tests.klass_helpers import SKILLS
from tests.sums_course import SUMS

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def two_courses(klass, monkeypatch):
    monkeypatch.setitem(registry.COURSES, "sums", SUMS)
    with klass.factory() as db:
        seed_klass(db)
    return klass


@pytest.fixture
def only_sums(two_courses, monkeypatch):
    """No regular expressions course at all, and an error if anything still calls its code."""
    def boom(*_a, **_k):
        raise AssertionError("the engine called the regular expressions course")
    monkeypatch.delitem(registry.COURSES, "regex")
    for name in ("check", "diagnose", "clean", "reveals_answer", "coverage", "matches", "error_text"):
        monkeypatch.setattr(RegexCourse, name, boom)

    class Broken:
        compile = staticmethod(boom)
    monkeypatch.setattr(checker, "re", Broken)
    return two_courses


def test_one_full_loop_without_regular_expressions(only_sums, monkeypatch):
    from app.llm import client as llm
    prompts, real = [], llm.complete

    async def spy(system, messages, **kw):
        prompts.append(system + "\n" + messages[-1]["content"])
        return await real(system, messages, **kw)
    monkeypatch.setattr(llm, "complete", spy)
    klass, who = only_sums, only_sums.join("CLASS1")

    # the map and the lesson
    m = klass.get(who, "/skills?course=sums")
    assert m["course"] == {"course": "sums", "title": "Sums"} and [s["skill"] for s in m["skills"]] == ["carrying"]
    assert m["next"]["kind"] == "lesson"
    lesson = klass.get(who, "/skills/carrying/lesson")
    assert (lesson["course"], lesson["number"], lesson["of"], lesson["exercise"]["key"]) == ("sums", 1, 1, ["13"])
    klass.post(who, "/lesson/complete", {"skill": "carrying"})

    # a wrong answer, its diagnosis and a targeted reply
    s = klass.post(who, "/sessions", {"skill": "carrying"})
    sid = s["session_id"]
    assert (s["course"], s["skill_name"]) == ("sums", "Carrying") and s["opening"].startswith("Write a number for the task")
    bad = klass.turn(who, sid, kind="attempt", pattern="forty")
    assert bad["items"][-1]["feedback"]["text"] == "That number cannot run yet: write digits only"
    s = klass.turn(who, sid, kind="attempt", pattern="32")
    assert s["items"][-2]["feedback"]["text"] == "1 of 3 test strings behave as the task asks."
    assert "What happens to the ten" in s["tutor_message"]
    assert s["items"][-1]["annotation"] == {"pattern": "32", "start": 0, "end": 2, "note": "Is every ten counted?"}
    s = klass.turn(who, sid, kind="attempt", pattern="32")
    assert "8 + 5" in s["tutor_message"]                                   # a repeated misconception: a worked example

    # solved with help: the check question, then the next problem
    s = klass.turn(who, sid, kind="attempt", pattern="42")
    assert s["phase"] == "check"
    check = klass.get(who, f"/sessions/{sid}/check")
    assert (check["course"], check["problem"]["title"]) == ("sums", "Two boats")
    assert klass.post(who, f"/sessions/{sid}/check", {"pattern": "73"})["feedback"]["correct"]
    s = klass.post(who, "/sessions", {"skill": "carrying"})
    assert s["problem"]["title"] == "Two trains"
    s = klass.turn(who, sid, kind="attempt", pattern="82", explanation="The ones make twelve, so I carry one ten over to the tens.")
    assert s["session_over"]

    # progress
    p = klass.get(who, "/progress?course=sums")
    assert [(i["title"], i["solved"], i["alone"]) for i in p["skills"][0]["items"]] == [("Two buses", True, True), ("Two trains", True, True)]
    assert p["ideas"] == [{"skill": "carrying", "idea": "Where the extra ten goes", "settled": True}]

    # no prompt mentions the other subject, and the scorer used the words of this one
    assert len(prompts) == 3 and "reasoning about a sum" in prompts[-1]
    for text in prompts:
        assert not [w for w in ("regular expression", "pattern", "regex") if w in text.lower()], text

    # what staff see
    with klass.factory() as db:
        assert [d.action for d in db.query(Decision).order_by(Decision.decision_id)] == [
            "targeted_question", "worked_example", "check_question", "next_problem"]
        t = staff.inspect_decision(db, db.query(Decision).order_by(Decision.decision_id).first().decision_id)
        assert t["course"] == "sums" and t["diagnosis"]["repair"] == "42" and len(t["learner"]["tests"]) == 3
        db.add(DiagnosisItem(turn_id=db.query(DiagnosisRow).first().turn_id))
        db.commit()
        nxt = research.next_answer(db, User(user_id=1))
        assert nxt["course"] == "sums" and [x["code"] for x in nxt["labels"]] == ["lost_carry"]
        asyncio.run(research.llm_labels(db))
        assert "behind a wrong sum" in prompts[-1] and "lost_carry" in prompts[-1]


def test_replies_may_not_hand_over_the_answer(only_sums, monkeypatch):
    from app.llm import client as llm

    async def leak(system, messages, **kw):
        return llm.LLMResult("It is 42.", "test")
    monkeypatch.setattr(llm, "complete", leak)
    klass, who = only_sums, only_sums.join("CLASS1")
    klass.post(who, "/lesson/complete", {"skill": "carrying"})
    sid = klass.post(who, "/sessions", {"skill": "carrying"})["session_id"]
    assert klass.turn(who, sid, kind="attempt", pattern="32")["tutor_message"] == "Which column would you add first?"
    with klass.factory() as db:
        assert db.query(Decision).one().drafts[0]["issues"] == ["reveals a number that solves the problem"]


def test_the_study_does_not_notice_a_second_course(two_courses):
    klass, who = two_courses, two_courses.join()
    assert [s["skill"] for s in klass.get(who, "/skills")["skills"]] == list(SKILLS)
    for path in ("/skills?course=sums", "/progress?course=sums", "/skills/carrying/lesson"):
        klass.get(who, path, 404)
    klass.post(who, "/lesson/complete", {"skill": "carrying"}, 404)
    klass.lessons(who)
    assert klass.get(who, "/skills")["stage"] == "pretest"
    klass.test(who, "pre")
    klass.post(who, "/sessions", {"skill": "carrying"}, 409)
    for skill in SKILLS:
        assert klass.get(who, "/skills")["next"]["skill"] == skill
        klass.post(who, f"/sessions/{klass.post(who, '/sessions', {'skill': skill})['session_id']}/end")
    assert klass.get(who, "/skills")["stage"] == "posttest"


def test_both_courses_side_by_side(two_courses):
    klass, who = two_courses, two_courses.join("CLASS1")
    assert [(c["course"], len(c["skills"])) for c in klass.get(who, "/courses")] == [("regex", 4), ("sums", 1)]
    for skill, wrong in (("groups", "^ha{2,}$"), ("carrying", "32")):
        klass.post(who, "/lesson/complete", {"skill": skill})
        klass.turn(who, klass.post(who, "/sessions", {"skill": skill})["session_id"], kind="attempt", pattern=wrong)
    assert [i["skill"] for i in klass.get(who, "/progress")["ideas"]] == ["groups"]
    assert [i["skill"] for i in klass.get(who, "/progress?course=sums")["ideas"]] == ["carrying"]
    klass.get(who, "/skills?course=nothing", 404)


def test_codes_are_unique_across_courses():
    """Skills and misconceptions are stored under their code alone."""
    courses = [*registry.COURSES.values(), SUMS]
    for codes in ([s.code for c in courses for s in c.skills], [m.code for c in courses for m in c.misconceptions],
                  [p["key"] for c in courses for p in (*c.practice, *c.checks)]):
        assert len(codes) == len(set(codes))
    with pytest.raises(LookupError):
        registry.for_skill("nothing")


def test_the_test_course_never_reaches_a_real_database(tmp_path):
    """A normal start, in its own process and with a new file, creates the regular expressions course and no other."""
    assert set(registry.COURSES) == {"regex"}
    for f in [*(BACKEND / "app").rglob("*.py"), *(BACKEND / "scripts").glob("*.py")]:
        assert "sums_course" not in f.read_text(encoding="utf-8") and "SumsCourse" not in f.read_text(encoding="utf-8"), f
    code = ("from app.main import startup; startup()\nfrom app.db import SessionLocal; from app.models import *\n"
            "with SessionLocal() as db: print(sorted({s.course for s in db.query(Skill)}), db.query(Skill).count())")
    env = {**os.environ, "TUTOR_NO_DOTENV": "1", "DATABASE_URL": f"sqlite:///{(tmp_path / 'new.db').as_posix()}",
           "SEED_ON_STARTUP": "1", "STUDY_DESIGN": "klass"}
    r = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    assert r.stdout.split("\n")[0] == "['regex'] 4"
