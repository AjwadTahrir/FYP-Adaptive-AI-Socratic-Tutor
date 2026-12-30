"""Signal normalisation (report Section 3.3, FR4-3 to FR4-5). Pure Python.

e  incorrect answers in the last WINDOW learner turns, capped at 3, divided by 3
h  hint requests in the last WINDOW learner turns, capped at 3, divided by 3
t  response time relative to the learner's own running median:
   t = min(1, max(0, (r - 1) / 2)), r = response time / median
c  mean webcam confusion probability over the windows that overlap the turn
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import Iterable, Optional

WINDOW = 5
CAP = 3
MIN_TIMES_FOR_MEDIAN = 2


@dataclass
class PastTurn:
    kind: str                    # attempt | reply | hint
    problem_id: int
    is_correct: Optional[bool]   # None for hints and replies
    response_ms: Optional[int]


def errors_norm(history: list[PastTurn]) -> float:
    recent = history[-WINDOW:]
    n = sum(1 for p in recent if p.kind == "attempt" and p.is_correct is False)
    return min(CAP, n) / CAP


def hints_norm(history: list[PastTurn]) -> float:
    recent = history[-WINDOW:]
    n = sum(1 for p in recent if p.kind == "hint")
    return min(CAP, n) / CAP


def rt_norm(response_ms: Optional[int], previous_ms: Iterable[Optional[int]],
            min_prior: int = MIN_TIMES_FOR_MEDIAN) -> Optional[float]:
    """Klass uses min_prior=1: Table 4.47, step 2, compares with a single earlier time."""
    prior = [m for m in previous_ms if m and m > 0]
    if response_ms is None or response_ms <= 0 or len(prior) < min_prior:
        return None
    r = response_ms / median(prior)
    return round(min(1.0, max(0.0, (r - 1) / 2)), 4)


def webcam_conf(windows: Iterable[tuple[float, float, float]], start_ms: float, end_ms: float) -> Optional[float]:
    """windows: (window_start_ms, window_end_ms, confusion_prob)."""
    probs = [p for (ws, we, p) in windows if p is not None and ws < end_ms and we > start_ms]
    if not probs:
        return None
    return round(sum(probs) / len(probs), 4)


def consecutive_errors(history: list[PastTurn], problem_id: int) -> int:
    """Trailing incorrect attempts on the current problem (a correct one resets it)."""
    n = 0
    for p in reversed(history):
        if p.problem_id != problem_id:
            break
        if p.kind != "attempt":
            continue
        if p.is_correct:
            break
        n += 1
    return n
