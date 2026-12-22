import random

from app.stats import balanced_choice, cohens_kappa


def test_kappa_perfect_and_chance():
    assert cohens_kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0
    # classic example: po = 0.7, pe = 0.5 -> 0.4
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert cohens_kappa(a, b) == 0.4


def test_balanced_choice():
    rng = random.Random(1)
    assert balanced_choice({"adaptive": 2, "socratic": 1, "direct": 2}, rng) == "socratic"
