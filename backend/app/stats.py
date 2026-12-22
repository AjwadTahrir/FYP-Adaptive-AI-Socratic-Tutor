"""Small statistics helpers with no third-party dependencies."""
from __future__ import annotations

from collections import Counter


def cohens_kappa(a: list, b: list) -> float | None:
    """Cohen's kappa for two raters over the same items (FR11-4)."""
    if len(a) != len(b) or not a:
        return None
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb.get(k, 0) for k in ca) / (n * n)
    if pe == 1:
        return 1.0
    return round((po - pe) / (1 - pe), 4)


def stratum(pretest_score: float, cut: float) -> str:
    return "low" if pretest_score <= cut else "high"


def balanced_choice(counts: dict[str, int], rng) -> str:
    """Pick a condition with the fewest participants in this stratum (ties at random)."""
    m = min(counts.values())
    return rng.choice(sorted(k for k, v in counts.items() if v == m))
