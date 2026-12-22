"""Adaptive decision policy (report Section 3.3 and 4.8).

Pure Python with no I/O, so it can be unit-tested and replayed on logged
sessions. Two stages:

  Stage 1 sets the support level (independent, guided or explain) from the
          struggle score S, two overrides and the two-turn switching rule.
  Stage 2 picks the action from Table 3.2 using the latest behaviour
          (correctness and reasoning level of the answer, hints, timing).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

INDEPENDENT, GUIDED, EXPLAIN = "independent", "guided", "explain"
LEVELS = (INDEPENDENT, GUIDED, EXPLAIN)

ADAPTIVE, SOCRATIC, DIRECT = "adaptive", "socratic", "direct"
CONDITIONS = (ADAPTIVE, SOCRATIC, DIRECT)

SIGNAL_KEYS = ("e", "h", "t", "c")
DEFAULT_WEIGHTS = {"e": 0.3, "h": 0.3, "t": 0.3, "c": 0.1}
DEFAULT_LOWER, DEFAULT_UPPER = 0.3, 0.6
WEBCAM_CAP = 0.1

# Behaviours = rows of Table 3.2 (plus a single hint request and a text reply
# while the answer is still wrong, which the table folds into other rows).
CORRECT_REASONED = "correct_reasoned"
CORRECT_UNREASONED = "correct_unreasoned"
INCORRECT_FIRST = "incorrect_first"
INCORRECT_REPEATED = "incorrect_repeated"
HINT_REQUEST = "hint_request"
REPEATED_HINTS = "repeated_hints"
SHORT_REPLY = "short_reply"
SLOW_RESPONSE = "slow_response"
DISCUSSING = "discussing"
STUCK = "stuck"

# Ask-mode action for each behaviour (Table 3.2, "Tutor response" column).
ASK_ACTIONS = {
    CORRECT_REASONED: "challenge",            # move on to a harder problem
    CORRECT_UNREASONED: "ask_why",            # ask the learner to explain why
    INCORRECT_FIRST: "guiding_question",
    INCORRECT_REPEATED: "guiding_question",   # only reached in the Socratic condition
    HINT_REQUEST: "give_hint",
    REPEATED_HINTS: "simplify_or_worked_step",
    SHORT_REPLY: "simpler_question",
    SLOW_RESPONSE: "offer_hint",
    DISCUSSING: "guiding_question",
    STUCK: "simpler_question",                # only reached in the Socratic condition
}
EXPLAIN_ACTIONS = ("explain_then_check", "explain_why_it_works", "direct_answer")


@dataclass
class PolicyConfig:
    weights: dict = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    lower: float = DEFAULT_LOWER
    upper: float = DEFAULT_UPPER
    version_id: Optional[int] = None

    def __post_init__(self) -> None:
        if not 0 <= self.lower < self.upper <= 1:
            raise ValueError("thresholds must satisfy 0 <= lower < upper <= 1")
        for k in SIGNAL_KEYS:
            w = float(self.weights.get(k, 0.0))
            if w < 0:
                raise ValueError(f"weight {k} must be non-negative")
            self.weights[k] = w
        if self.weights["c"] > WEBCAM_CAP + 1e-9:
            raise ValueError("webcam weight is capped at 0.1 (FR6-8)")
        if sum(self.weights[k] for k in ("e", "h", "t")) <= 0:
            raise ValueError("at least one behavioural weight must be positive")


@dataclass
class TurnSignals:
    """Normalised signals for one learner turn. None means missing."""
    e: Optional[float] = None
    h: Optional[float] = None
    t: Optional[float] = None
    c: Optional[float] = None
    stuck: bool = False
    consecutive_errors: int = 0
    behaviour: str = DISCUSSING
    new_problem: bool = False


@dataclass
class PolicyState:
    """Carried between turns for the two-turn switching rule."""
    level: str = GUIDED
    pending: Optional[str] = None


@dataclass
class Decision:
    struggle_score: Optional[float]
    suggested_level: Optional[str]
    support_level: str
    mode: str          # "ask" or "explain"
    action: str
    behaviour: str
    reason: str        # override / threshold / pending / fixed
    state: PolicyState


def effective_weights(sig: TurnSignals, weights: dict) -> dict:
    """Shares of each available signal, summing to 1, webcam share <= 0.1."""
    avail = {k: weights[k] for k in SIGNAL_KEYS
             if getattr(sig, k) is not None and weights.get(k, 0) > 0}
    total = sum(avail.values())
    if total <= 0:
        return {}
    shares = {k: w / total for k, w in avail.items()}
    if shares.get("c", 0) > WEBCAM_CAP:
        rest = 1 - WEBCAM_CAP
        others = sum(v for k, v in shares.items() if k != "c")
        shares = {k: (WEBCAM_CAP if k == "c" else v / others * rest) for k, v in shares.items()}
    return shares


def struggle_score(sig: TurnSignals, weights: dict) -> Optional[float]:
    """S = weighted average of the available normalised signals (Section 3.3)."""
    shares = effective_weights(sig, weights)
    if not shares:
        return None
    s = sum(shares[k] * _clip(getattr(sig, k)) for k in shares)
    return round(s, 4)


def suggest_level(s: Optional[float], cfg: PolicyConfig) -> str:
    if s is None:
        return GUIDED
    if s < cfg.lower:
        return INDEPENDENT
    if s > cfg.upper:
        return EXPLAIN
    return GUIDED


def decide(sig: TurnSignals, cfg: PolicyConfig, state: PolicyState,
           condition: str = ADAPTIVE) -> Decision:
    """One policy decision. Returns the decision and the new state."""
    if condition not in CONDITIONS:
        raise ValueError(f"unknown condition {condition}")
    s = struggle_score(sig, cfg.weights)
    suggested = suggest_level(s, cfg)

    if condition == SOCRATIC:
        action = ASK_ACTIONS[sig.behaviour]
        return Decision(s, suggested, GUIDED, "ask", action, sig.behaviour, "fixed", PolicyState(GUIDED))
    if condition == DIRECT:
        correct = sig.behaviour in (CORRECT_REASONED, CORRECT_UNREASONED)
        action = "explain_why_it_works" if correct else "direct_answer"
        return Decision(s, suggested, EXPLAIN, "explain", action, sig.behaviour, "fixed", PolicyState(EXPLAIN))

    # ---- Stage 1: support level ----
    if sig.new_problem:
        state = PolicyState(GUIDED)
    if sig.stuck or sig.consecutive_errors >= 2:
        level, reason, new_state = EXPLAIN, "override", PolicyState(EXPLAIN)
    elif suggested == state.level:
        level, reason, new_state = state.level, "threshold", PolicyState(state.level)
    elif state.pending == suggested:
        level, reason, new_state = suggested, "threshold", PolicyState(suggested)
    else:
        level, reason, new_state = state.level, "pending", PolicyState(state.level, suggested)

    # ---- Stage 2: action ----
    if level == EXPLAIN:
        correct = sig.behaviour in (CORRECT_REASONED, CORRECT_UNREASONED)
        action, mode = ("explain_why_it_works" if correct else "explain_then_check"), "explain"
    else:
        action, mode = ASK_ACTIONS[sig.behaviour], "ask"
    return Decision(s, suggested, level, mode, action, sig.behaviour, reason, new_state)


def classify_behaviour(kind: str, *, is_correct: Optional[bool], reasoning_level: Optional[int],
                       attempts_on_problem: int, hints_on_problem: int, t: Optional[float],
                       word_count: int, stuck: bool = False) -> str:
    """Map the latest learner turn to a row of Table 3.2."""
    if stuck:
        return STUCK
    if kind == "hint":
        return REPEATED_HINTS if hints_on_problem >= 2 else HINT_REQUEST
    if is_correct:
        return CORRECT_REASONED if (reasoning_level or 1) >= 3 else CORRECT_UNREASONED
    if kind == "attempt" and attempts_on_problem >= 2:
        return INCORRECT_REPEATED
    if word_count < 4 and kind == "reply":
        return SHORT_REPLY
    if t is not None and t >= 0.67:
        return SLOW_RESPONSE
    return INCORRECT_FIRST if kind == "attempt" else DISCUSSING


def replay(turns: list[TurnSignals], cfg: PolicyConfig, condition: str = ADAPTIVE,
           drop_webcam: bool = False) -> list[Decision]:
    """Re-run the policy over one session's logged signals (FR10-5)."""
    state, out = PolicyState(), []
    for sig in turns:
        if drop_webcam:
            sig = TurnSignals(**{**sig.__dict__, "c": None})
        d = decide(sig, cfg, state, condition)
        state = d.state
        out.append(d)
    return out


def _clip(x: float) -> float:
    return max(0.0, min(1.0, float(x)))
