"""Diagnosis engine, learner model, history and policy as pure functions."""
import itertools

import pytest

from app.course.regex.diagnosis import diagnose
from app.course.regex.edits import create_edits
from app.course.regex.tokens import Unsupported, tokenize
from app.learner import history as hs
from app.learner.bkt import BktParams, update
from app.policy import klass as k
from app.stats import classification_report, weighted_kappa


def T(match, nomatch):
    return [{"text": x, "match": True} for x in match] + [{"text": x, "match": False} for x in nomatch]


HA = T(["haha", "hahaha"], ["ha", "hah", "hahah", "ahaha"])
PETS = T(["cat", "dog"], ["cats", "hotdog", "catdog", "bird", "c"])

# Table 3.1: every misconception with its example and repair
TABLE_31 = [
    ("^[cat|dog]$", PETS, "class_as_group", "^(cat|dog)$"),
    ("^[a-z]+$", T(["Hello", "abc", "ABC"], ["abc1", "", "a b"]), "incomplete_range", "^[a-zA-Z]+$"),
    ("^[0-9]+.[0-9]+$", T(["3.14", "10.5"], ["3x14", "314", "5."]), "unescaped_dot", r"^[0-9]+\.[0-9]+$"),
    ("^[0-9]*$", T(["7", "2048"], ["", "12a", "a12"]), "star_plus", "^[0-9]+$"),
    ("^[0-9]{3,}$", T(["123", "007"], ["12", "1234", "a123"]), "repeat_count", "^[0-9]{3}$"),
    ("^cat", T(["cat"], ["cats", "bobcat"]), "anchor", "^cat$"),
    ("^ha{2,}$", HA, "quantifier_scope", "^(ha){2,}$"),
    ("^cat|dog$", PETS, "alternation_scope", "^(cat|dog)$"),
]


@pytest.mark.parametrize("wrong,tests,code,repair", TABLE_31, ids=[r[2] for r in TABLE_31])
def test_table_3_1(wrong, tests, code, repair):
    d = diagnose(wrong, tests)
    assert (d.code, d.repair, d.level, d.reason) == (code, repair, 1, None)
    assert d.time_ms < 1000 and wrong[slice(*d.focus)]


def test_pairs_of_the_same_label():
    d = diagnose("cat", T(["cat"], ["cats", "bobcat"]))
    assert (d.code, d.repair, d.level) == ("anchor", "^cat$", 2)
    assert diagnose("^[0-9]+.[0-9]+.[0-9]+$", T(["1.2.3"], ["1x2.3", "1.2x3", "1x2x3"])).code == "unescaped_dot"


def test_two_different_mistakes_stay_unknown():
    d = diagnose("^ha{2,}", HA + T([], ["hahax"]))
    assert d.is_unknown and d.reason == "no_repair" and d.repair is None


def test_several_labels_are_unknown():
    d = diagnose("^a*$", T(["a"], ["", "aa"]))               # a{1} is not tried for *, but the class of fixes is
    assert d.code in (None, "star_plus")
    d = diagnose("a", T(["ab"], ["a", "b"]))
    assert d.is_unknown


def test_limits_and_syntax():
    assert diagnose("^ha{2,}$", HA, max_edits=30).reason == "limit"          # a repair exists, the level is incomplete
    ticks = itertools.count(0, 0.5)
    assert diagnose("^ha{2,}$", HA, clock=lambda: next(ticks)).reason == "limit"
    assert diagnose("^(ha{2,}$", HA).reason == "invalid"
    for p in (r"^(?=ha).*$", r"^(h)a\1$", "^(?P<x>ha)+$", "^h+?$", r"\bha"):
        assert diagnose(p, HA).reason == "unsupported", p


def test_catastrophic_pattern_stays_inside_the_time_limit():
    d = diagnose("^(a+)+b$", T(["b" * 3], ["a" * 40 + "!", "ab"]))
    assert d.is_unknown and d.time_ms < 1000


@pytest.mark.parametrize("p", ["^ha{2,}$", r"\.[a-z\]]+(?:x|y)*", "[]a]", "a{,3}b{x}", "(a(b|c)?)+"])
def test_tokens_give_the_pattern_back(p):
    assert "".join(t.text for t in tokenize(p)) == p


def test_edits_are_stable_and_unique():
    a, b = create_edits("^ha{2,}|x$", HA), create_edits("^ha{2,}|x$", HA)
    assert a == b and len({(e.label, e.pattern) for e in a}) == len(a)
    with pytest.raises(Unsupported):
        create_edits("(?!x)", HA)


def test_bkt_values():
    p, out = 0.30, []
    for correct, helped in ((False, False), (False, True), (True, True), (True, False)):
        p = update(p, correct, helped)
        out.append(round(p, 3))
    assert out == [0.146, 0.119, 0.251, 0.642]                               # Table 4.47
    assert round(update(0.30, True, False), 2) == 0.69 and round(update(0.30, True, True), 2) == 0.45
    for bad in ({"slip": 0}, {"slip": 0.5}, {"learn": 1}):
        with pytest.raises(ValueError):
            BktParams(**bad)


def test_history():
    h = hs.seen(hs.History())
    assert h.status == "new"
    assert hs.seen(h).status == "repeated"
    assert hs.seen(hs.helped(h, "specific_hint")).status == "returned"
    r = hs.seen(hs.resolved(h))
    assert (r.status, r.recurrences, r.times_seen) == ("returned", 1, 2)
    assert hs.resolved(hs.History()).status is None


TABLE_32 = {("new", False): "targeted_question", ("new", True): "targeted_explanation",
            ("repeated", False): "specific_hint", ("repeated", True): "worked_example",
            ("returned", False): "worked_example", ("returned", True): "worked_example"}


@pytest.mark.parametrize("status,explain", TABLE_32)
def test_table_3_2(status, explain):
    s = k.Situation(e=.33, h=0, target="x", status=status, consecutive_errors=2 if explain else 1)
    c = k.choose(s, k.Config(), k.State(), k.DIAGNOSIS)
    assert c.action == TABLE_32[status, explain]
    for cond, cfg in ((k.STRUGGLE, k.Config()), (k.DIAGNOSIS, k.Config(use_diagnosis=False))):
        g = k.choose(s, cfg, k.State(), cond)
        assert g.action == ("general_explanation" if explain else "guiding_question") and g.target is None
        assert (g.score, g.level, g.reason, g.state) == (c.score, c.level, c.reason, c.state)


def test_level_needs_two_turns_in_a_row():
    cfg, s = k.Config(), k.Situation(e=0, h=0, t=0)
    a = k.choose(s, cfg, k.State(), k.STRUGGLE)
    b = k.choose(s, cfg, a.state, k.STRUGGLE)
    assert (a.level, a.reason, b.level) == ("guided", "hold", "independent")
    assert k.choose(k.Situation(stuck=True), cfg, b.state, k.STRUGGLE).level == "explain"
    assert k.choose(k.Situation(e=0, new_problem=True), cfg, b.state, k.STRUGGLE).level == "guided"


def test_correct_answers_and_hints():
    ch = lambda **kw: k.choose(k.Situation(**kw), k.Config(), k.State(), k.DIAGNOSIS).action  # noqa: E731
    assert ch(correct=True, helped=True) == "check_question"
    assert ch(correct=True) == "ask_why" and ch(correct=True, reasoning=3) == "next_problem"
    assert ch(correct=True, asked_why=True) == "next_problem"
    assert ch(hint=True) == "general_hint" and ch(hint=True, target="x", status="new") == "specific_hint"
    assert ch(hint=True, stuck=True, target="x", status="new") == "targeted_explanation"
    assert k.struggle(k.Situation()) is None and k.struggle(k.Situation(e=1, h=0)) == .5


def test_metrics():
    r = classification_report(["a", "a", "b", "unknown"], ["a", "unknown", "a", "a"], ["a", "b"], "unknown")
    assert r["per_code"]["a"] == {"precision": 1 / 3, "recall": .5, "f1": .4, "support": 2, "predicted": 3}
    assert r["per_code"]["b"]["f1"] == 0 and r["macro_f1"] == .2 and r["coverage"] == .75
    assert weighted_kappa([0, 1, 2], [0, 1, 2], 3) == 1 and weighted_kappa([0, 2], [2, 0], 3) == -1
