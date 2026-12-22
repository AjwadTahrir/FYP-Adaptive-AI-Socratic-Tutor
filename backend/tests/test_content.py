import re

from app.checker import check_pattern, matches_of
from app.content import TEST_FORMS, TUTOR_PROBLEMS


def test_tutor_references_pass_all_tests():
    for p in TUTOR_PROBLEMS:
        r = check_pattern(p["reference"], p["tests"])
        assert r.is_correct, (p["key"], r.failing)


def test_tutor_tests_reject_a_naive_answer():
    # every problem must have at least one test that a pattern without anchors/escapes would fail
    naive = {"P06": r"\d{4}", "P08": r"ha{2,}", "P11": r"[a-z0-9]+@siswa.um.edu.my", "P09": r"cat|dog"}
    by_key = {p["key"]: p for p in TUTOR_PROBLEMS}
    for key, pat in naive.items():
        assert not check_pattern(pat, by_key[key]["tests"]).is_correct, key


def test_tests_reject_near_miss_patterns():
    """A vowel left out, a range one short, a missing anchor... must not pass as correct.
    Only mutants that behave exactly like the reference under re.search are exempt."""
    from tests.content_mutants import mutants

    # {n} and {n,} find the same strings with re.search when nothing follows the run
    equivalent = {"P03": {r"\d{3}"}, "A3": {"z{2}"}, "B3": {"!{3}"}, "C3": {"-{2}"}}
    items = [(p["key"], p["reference"], p["tests"]) for p in TUTOR_PROBLEMS]
    items += [(f"{form}{it['item_no']}", it["reference"], it["tests"])
              for form, its in TEST_FORMS.items() for it in its if it["item_type"] == "write"]
    gaps = {key: sorted(m for m in mutants(ref) - equivalent.get(key, set())
                        if check_pattern(m, tests).is_correct)
            for key, ref, tests in items}
    assert not any(gaps.values()), {k: v for k, v in gaps.items() if v}


def test_forms_are_parallel():
    shapes = {f: [(i["item_no"], i["item_type"], i["concept"]) for i in items] for f, items in TEST_FORMS.items()}
    assert shapes["A"] == shapes["B"] == shapes["C"]
    assert len(shapes["A"]) == 8


def test_write_items_reference_correct():
    for form, items in TEST_FORMS.items():
        for it in items:
            if it["item_type"] == "write":
                assert check_pattern(it["reference"], it["tests"]).is_correct, (form, it["item_no"])


def test_predict_items_have_similar_key_sizes():
    sizes = {}
    for form, items in TEST_FORMS.items():
        for it in items:
            if it["item_type"] == "predict":
                key = matches_of(it["pattern"], it["options"])
                assert 0 < len(key) < len(it["options"])
                re.compile(it["pattern"])
                sizes.setdefault(it["item_no"], set()).add(len(key))
    for no, s in sizes.items():
        assert len(s) == 1, f"item {no} answer-key size differs across forms: {s}"
