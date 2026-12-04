from app.content import TUTOR_PROBLEMS
from app.llm import verify

# the problem shape verify.py gets from tutor.problem_dict
P = {p["key"]: {"prompt": p["prompt"], "reference": p["reference"], "tests": p["tests"], "hints": p["hints"]}
     for p in TUTOR_PROBLEMS}


def test_leak_without_backticks_is_caught():
    assert verify.leaks_answer("You could try [aeiou] here.", P["P01"])
    assert verify.leaks_answer("What about colou?r?", P["P04"])
    assert verify.leaks_answer('Something like "^\\d{4}$" works.', P["P06"])
    assert verify.leaks_answer("The plate is ^[A-Z]{1,3} \\d{1,4}$ in full.", P["P07"])


def test_partial_patterns_and_plain_words_are_not_leaks():
    assert not verify.leaks_answer("Square brackets [ ] hold a set. Which vowels go inside?", P["P01"])
    assert not verify.leaks_answer("Your pattern \\d{4} is close. What stops extra digits (like in 12345)?", P["P06"])
    assert not verify.leaks_answer("Think about the words color and colour: which letter is optional?", P["P04"])
    assert not verify.leaks_answer("What does ^ do at the start? Keep going!", P["P05"])


def test_learner_pattern_may_be_quoted_back_without_backticks():
    assert not verify.leaks_answer("Your [aeiou] passes. Why does it work?", P["P01"], allowed=("[aeiou]",))
