"""The two tutoring policies of the revised study (report Section 3.5, Algorithm 4.3).

  struggle     struggle score only: general help
  diagnosis    the same score and levels, plus Table 3.2 for the content of the help

Pure Python with no I/O: a stored turn replayed with the same version gives the same decision.
engine.py keeps the earlier three-condition policy for the records made with it."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.policy.engine import EXPLAIN, GUIDED, INDEPENDENT

STRUGGLE, DIAGNOSIS = "struggle", "diagnosis"
CONDITIONS = (STRUGGLE, DIAGNOSIS)

GUIDING_QUESTION, GENERAL_HINT, GENERAL_EXPLANATION = "guiding_question", "general_hint", "general_explanation"
TARGETED_QUESTION, SPECIFIC_HINT = "targeted_question", "specific_hint"
TARGETED_EXPLANATION, WORKED_EXAMPLE = "targeted_explanation", "worked_example"
ASK_WHY, NEXT_PROBLEM, CHECK_QUESTION = "ask_why", "next_problem", "check_question"

TARGETED = (TARGETED_QUESTION, SPECIFIC_HINT, TARGETED_EXPLANATION, WORKED_EXAMPLE)
TARGETED_HELP = (SPECIFIC_HINT, TARGETED_EXPLANATION, WORKED_EXAMPLE)     # changes repeated into returned
EXPLAIN_ACTIONS = (GENERAL_EXPLANATION, TARGETED_EXPLANATION, WORKED_EXAMPLE)

# Table 3.2: (status, is the level explain?) -> action
TABLE = {("new", False): TARGETED_QUESTION, ("new", True): TARGETED_EXPLANATION,
         ("repeated", False): SPECIFIC_HINT, ("repeated", True): WORKED_EXAMPLE,
         ("returned", False): WORKED_EXAMPLE, ("returned", True): WORKED_EXAMPLE}


@dataclass(frozen=True)
class Config:
    lower: float = 0.30
    upper: float = 0.60
    use_diagnosis: bool = True

    def __post_init__(self) -> None:
        if not 0 <= self.lower < self.upper <= 1:
            raise ValueError("the lower threshold must be below the upper one, both between 0 and 1")


@dataclass(frozen=True)
class State:
    level: str = GUIDED
    last_suggestion: Optional[str] = None


@dataclass(frozen=True)
class Situation:
    """Everything the policy may look at. Mastery is not here on purpose (Section 3.4)."""
    e: Optional[float] = None
    h: Optional[float] = None
    t: Optional[float] = None
    stuck: bool = False
    hint: bool = False
    consecutive_errors: int = 0
    new_problem: bool = False
    correct: bool = False
    helped: bool = False
    reasoning: Optional[int] = None
    asked_why: bool = False
    target: Optional[str] = None           # last diagnosis on this problem
    status: Optional[str] = None           # its state in the learner's history


@dataclass(frozen=True)
class Choice:
    score: Optional[float]
    suggested: str
    level: str
    action: str
    reason: str                            # why the level is what it is: override | threshold | hold
    basis: str                             # why the action was chosen, in one phrase
    target: Optional[str]
    state: State

    @property
    def mode(self) -> str:
        return "explain" if self.action in EXPLAIN_ACTIONS else "ask"


def struggle(s: Situation) -> Optional[float]:
    vals = [v for v in (s.e, s.h, s.t) if v is not None]
    return sum(vals) / len(vals) if vals else None


def suggest(score: Optional[float], cfg: Config) -> str:
    if score is None:
        return GUIDED
    return INDEPENDENT if score < cfg.lower else EXPLAIN if score > cfg.upper else GUIDED


def choose(s: Situation, cfg: Config, state: State, condition: str) -> Choice:
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition}")
    if s.new_problem:
        state = State()
    score = struggle(s)
    suggested = suggest(score, cfg)
    if s.stuck or s.consecutive_errors >= 2:
        level, reason = EXPLAIN, "override"
    elif suggested == state.last_suggestion or suggested == state.level:
        level, reason = suggested, "threshold"
    else:
        level, reason = state.level, "hold"
    new_state = State(level, suggested)

    target = s.target if cfg.use_diagnosis and condition == DIAGNOSIS else None
    explain = level == EXPLAIN
    if s.correct:
        target = None
        if s.helped:
            action, basis = CHECK_QUESTION, "solved after help"
        elif (s.reasoning or 1) >= 3:
            action, basis = NEXT_PROBLEM, "solved alone with clear reasoning"
        elif s.asked_why:
            action, basis = NEXT_PROBLEM, "solved alone, reasoning already asked for once"
        else:
            action, basis = ASK_WHY, "solved alone, reasoning missing or vague"
    elif s.hint and not explain:
        action = SPECIFIC_HINT if target else GENERAL_HINT
        basis = "hint requested, diagnosis known" if target else "hint requested, no diagnosis in use"
    elif target:
        status = "returned" if s.status == "resolved" else s.status or "new"
        action, basis = TABLE[(status, explain)], f"{status} misconception at the {level} level"
    else:
        action = GENERAL_EXPLANATION if explain else GUIDING_QUESTION
        basis = f"no diagnosis in use, general help at the {level} level"
    return Choice(score, suggested, level, action, reason, basis, target, new_state)
