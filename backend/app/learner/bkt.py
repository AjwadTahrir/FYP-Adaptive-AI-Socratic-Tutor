"""Bayesian Knowledge Tracing (report Sections 3.4 and 4.9.2). Pure and course-independent.

The parameters are hand-set research assumptions, not values estimated from data. They are stored
with each policy version, so a change is always visible in the logs.

Help and wrong answers: Algorithm 4.2 sets guess = 0.60 whenever help was used, but the worked example
(Table 4.47, step 3: 0.146 -> 0.119) is only reached when a wrong answer keeps guess = 0.20. Section 3.4
gives the reason for 0.60 as "a correct answer after a hint is weaker evidence", so the higher value is
applied to correct answers only."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BktParams:
    initial: float = 0.30
    slip: float = 0.10
    guess: float = 0.20
    guess_helped: float = 0.60
    learn: float = 0.10
    ready: float = 0.80            # skill map label only

    def __post_init__(self) -> None:
        for k, v in asdict(self).items():
            if not 0 < v < 1:
                raise ValueError(f"{k} must be between 0 and 1")
        if self.slip + max(self.guess, self.guess_helped) >= 1:
            raise ValueError("slip + guess must stay below 1, or a correct answer would lower the estimate")

    @classmethod
    def of(cls, d: dict | None) -> "BktParams":
        return cls(**(d or {}))


def update(p: float, correct: bool, helped: bool, k: BktParams = BktParams()) -> float:
    if correct:
        g = k.guess_helped if helped else k.guess
        q = p * (1 - k.slip) / (p * (1 - k.slip) + (1 - p) * g)
    else:
        q = p * k.slip / (p * k.slip + (1 - p) * (1 - k.guess))
    return q + (1 - q) * k.learn
