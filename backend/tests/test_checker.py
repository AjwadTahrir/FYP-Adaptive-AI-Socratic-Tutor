from app.checker import check_pattern, clean_pattern, score_predict

TESTS = [{"text": "1234", "match": True}, {"text": "12345", "match": False}, {"text": "abc", "match": False}]


def test_correct_and_partial():
    assert check_pattern(r"^\d{4}$", TESTS).is_correct
    r = check_pattern(r"\d{4}", TESTS)
    assert not r.is_correct and r.passed == 2 and r.correctness_level == 2


def test_invalid_pattern():
    r = check_pattern("([a-z", TESTS)
    assert not r.valid and "valid" in r.error and r.correctness_level == 1


def test_catastrophic_backtracking_times_out():
    evil = [{"text": "a" * 32 + "!", "match": False}]
    r = check_pattern(r"^(a+)+$", evil, timeout_s=0.5)
    assert r.timed_out and not r.valid


def test_clean_pattern():
    assert clean_pattern(" /^ab$/ ") == "^ab$"
    assert clean_pattern("`[a-z]`") == "[a-z]"
    assert clean_pattern("r'\\d+'") == "\\d+"


def test_score_predict():
    assert score_predict(["a", "b"], ["b", "a"])
    assert not score_predict(["a"], ["a", "b"])
