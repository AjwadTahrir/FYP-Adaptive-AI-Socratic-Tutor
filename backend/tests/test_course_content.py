"""The practice problems, checks and lessons: solvable, separable, diagnosable, and apart from the tests."""
import re

import pytest

from app import content as study_content
from app.checker import check_pattern
from app.course.regex import REGEX
from app.course.regex.content import CHECKS, PRACTICE
from app.course.regex.diagnosis import diagnose
from app.course.regex.mutants import coverage, mutants

ALL = PRACTICE + CHECKS
by_key = pytest.mark.parametrize("p", ALL, ids=lambda p: p["key"])


@by_key
def test_reference_passes_and_test_strings_reject_every_wrong_pattern(p):
    assert check_pattern(p["reference"], p["tests"]).is_correct
    rows = coverage(p["reference"], p["tests"])
    assert rows and [r for r in rows if not r["rejected"]] == []


@by_key
def test_expected_misconceptions_are_diagnosed(p):
    """Every wrong pattern made for an expected misconception gets that label or an honest 'unknown', and
    each expected misconception is named for at least one of them."""
    named = set()
    for code, wrong in mutants(p["reference"]):
        d = diagnose(wrong, p["tests"])
        assert d.code in (code, None), (wrong, code, d)
        if d.code:
            named.add(code)
            assert check_pattern(d.repair, p["tests"]).is_correct
    assert set(p["misconceptions"]) == named


def test_three_problems_per_skill_and_one_check_each():
    for s in REGEX.skills:
        assert sum(p["skill"] == s.code for p in PRACTICE) == 3
    pairs = {c["source"]: c for c in CHECKS}
    for p in PRACTICE:
        c = pairs[p["key"]]
        assert c["skill"] == p["skill"] and set(c["misconceptions"]) >= set(p["misconceptions"])


def test_every_misconception_is_expected_somewhere():
    assert {c for p in PRACTICE for c in p["misconceptions"]} == {m.code for m in REGEX.misconceptions}
    assert len(REGEX.misconceptions) == 8


def _lesson_patterns():
    for lesson in REGEX.lessons.values():
        for s in lesson["sections"]:
            yield from s["examples"]


def test_lesson_examples_and_exercises_are_true():
    for e in _lesson_patterns():
        assert all(re.search(e["pattern"], x) for x in e["match"]), e
        assert not any(re.search(e["pattern"], x) for x in e["nomatch"]), e
    for lesson in REGEX.lessons.values():
        ex = lesson["exercise"]
        hits = [o for o in ex["options"] if re.search(ex["pattern"], o)]
        assert 0 < len(hits) < len(ex["options"])


def test_lessons_practice_checks_and_tests_share_no_pattern():
    tests = {(i.get("reference") or i.get("pattern")) for f in study_content.TEST_FORMS.values() for i in f}
    practice = [p["reference"] for p in ALL]
    lessons = {e["pattern"] for e in _lesson_patterns()} | {v["exercise"]["pattern"] for v in REGEX.lessons.values()}
    assert len(practice) == len(set(practice))
    assert not set(practice) & tests and not set(practice) & lessons and not lessons & tests


@by_key
def test_teaching_material_never_solves_the_problem(p):
    from app.llm import verify
    for m in REGEX.misconceptions:
        for text in (m.question, m.hint, m.explanation, m.worked_example):
            assert not verify.leaks_answer(text.replace("{focus}", "x"), p), (p["key"], m.code, text)
            assert not verify.labels_learner(text)
    for h in p["hints"]:
        assert not verify.leaks_answer(h, p)
