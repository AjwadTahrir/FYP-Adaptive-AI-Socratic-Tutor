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


def weighted_kappa(a: list[int], b: list[int], k: int) -> float | None:
    """Cohen's kappa with linear weights for ordered categories 0..k-1 (Study 2)."""
    if len(a) != len(b) or not a:
        return None
    n, ca, cb = len(a), Counter(a), Counter(b)
    seen = sum(abs(x - y) for x, y in zip(a, b)) / n
    chance = sum(ca[i] * cb[j] * abs(i - j) for i in range(k) for j in range(k)) / (n * n)
    return 1.0 if chance == 0 else round(1 - seen / chance, 4)


def classification_report(truth: list, pred: list, codes: list, unknown: str) -> dict:
    """Study 1. "unknown" is no class of its own: predicting it for a known label is a miss (recall), and naming
    a code where the raters said unknown is a wrong name (precision)."""
    per = {}
    for c in codes:
        tp = sum(t == c and p == c for t, p in zip(truth, pred))
        said, real = pred.count(c), truth.count(c)
        prec, rec = tp / said if said else None, tp / real if real else None
        f1 = None if not real and not said else 2 * tp / (said + real)
        per[c] = {"precision": prec, "recall": rec, "f1": f1, "support": real, "predicted": said}
    f = [v["f1"] for v in per.values() if v["support"]]
    named = [(t, p) for t, p in zip(truth, pred) if p != unknown]
    matrix = Counter(zip(truth, pred))
    return {"n": len(truth), "per_code": per, "macro_f1": sum(f) / len(f) if f else None,
            "coverage": len(named) / len(truth) if truth else None,
            "named_agreement": sum(t == p for t, p in named) / len(named) if named else None,
            "accuracy": sum(t == p for t, p in zip(truth, pred)) / len(truth) if truth else None,
            "confusion": [{"truth": t, "predicted": p, "n": n} for (t, p), n in sorted(matrix.items())]}
