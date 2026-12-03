import pytest

from app.policy import engine as pe
from app.policy.engine import (EXPLAIN, GUIDED, INDEPENDENT, PolicyConfig, PolicyState, TurnSignals,
                               classify_behaviour, decide, replay, struggle_score)
from app.policy.signals import PastTurn, consecutive_errors, errors_norm, hints_norm, rt_norm, webcam_conf

CFG = PolicyConfig()


def test_worked_example_from_report():
    # one wrong answer, one hint, reply twice as slow as usual, no webcam -> 0.39, guided
    sig = TurnSignals(e=1 / 3, h=1 / 3, t=0.5, behaviour=pe.INCORRECT_FIRST)
    assert struggle_score(sig, CFG.weights) == pytest.approx(0.3889, abs=1e-3)
    assert decide(sig, CFG, PolicyState()).support_level == GUIDED


def test_missing_signal_rescales_weights():
    sig = TurnSignals(e=1.0, h=0.0, t=None)
    assert struggle_score(sig, CFG.weights) == pytest.approx(0.5)


def test_webcam_share_never_exceeds_cap():
    sig = TurnSignals(e=0, h=0, t=None, c=1.0)           # t missing would push c to 0.1/0.7
    assert struggle_score(sig, CFG.weights) == pytest.approx(0.1)
    shares = pe.effective_weights(sig, CFG.weights)
    assert shares["c"] == pytest.approx(0.1) and sum(shares.values()) == pytest.approx(1)


def test_webcam_weight_above_cap_rejected():
    with pytest.raises(ValueError):
        PolicyConfig(weights={"e": 0.3, "h": 0.3, "t": 0.3, "c": 0.2})


def test_stuck_override_is_immediate():
    d = decide(TurnSignals(e=0, h=0, stuck=True, behaviour=pe.STUCK), CFG, PolicyState(INDEPENDENT))
    assert d.support_level == EXPLAIN and d.mode == "explain" and d.reason == "override"


def test_two_errors_on_same_step_override():
    sig = TurnSignals(e=2 / 3, h=0, consecutive_errors=2, behaviour=pe.INCORRECT_REPEATED)
    assert decide(sig, CFG, PolicyState(GUIDED)).action == "explain_then_check"


def test_two_turn_rule_delays_switch():
    low = TurnSignals(e=0, h=0, t=0, behaviour=pe.CORRECT_REASONED)
    d1 = decide(low, CFG, PolicyState(GUIDED))
    assert d1.support_level == GUIDED and d1.reason == "pending"
    d2 = decide(low, CFG, d1.state)
    assert d2.support_level == INDEPENDENT


def test_pending_cleared_by_different_suggestion():
    low = TurnSignals(e=0, h=0, t=0, behaviour=pe.CORRECT_REASONED)
    high = TurnSignals(e=1, h=1, t=1, behaviour=pe.INCORRECT_FIRST)
    d1 = decide(low, CFG, PolicyState(GUIDED))
    d2 = decide(high, CFG, d1.state)          # suggests explain, not independent
    assert d2.support_level == GUIDED and d2.state.pending == EXPLAIN


def test_new_problem_resets_to_guided():
    sig = TurnSignals(e=0, h=0, t=0, new_problem=True, behaviour=pe.INCORRECT_FIRST)
    d = decide(sig, CFG, PolicyState(EXPLAIN))
    assert d.support_level == GUIDED


def test_stage2_correct_without_reasoning_asks_why():
    sig = TurnSignals(e=0, h=0, t=0, behaviour=pe.CORRECT_UNREASONED)
    assert decide(sig, CFG, PolicyState(INDEPENDENT)).action == "ask_why"


def test_stage2_explain_level_correct_answer():
    sig = TurnSignals(e=1, h=1, t=1, behaviour=pe.CORRECT_UNREASONED)
    d = decide(sig, CFG, PolicyState(EXPLAIN))
    assert d.action == "explain_why_it_works"


def test_fixed_conditions():
    sig = TurnSignals(e=1, h=1, t=1, stuck=True, behaviour=pe.STUCK)
    assert decide(sig, CFG, PolicyState(), "socratic").mode == "ask"
    d = decide(TurnSignals(e=0, h=0, behaviour=pe.INCORRECT_FIRST), CFG, PolicyState(), "direct")
    assert d.mode == "explain" and d.action == "direct_answer"
    # struggle score is still logged in fixed conditions
    assert decide(sig, CFG, PolicyState(), "socratic").struggle_score == pytest.approx(1.0)


def test_classify_behaviour_rows():
    kw = dict(is_correct=None, reasoning_level=None, attempts_on_problem=0, hints_on_problem=0, t=None, word_count=10)
    assert classify_behaviour("hint", **{**kw, "hints_on_problem": 1}) == pe.HINT_REQUEST
    assert classify_behaviour("hint", **{**kw, "hints_on_problem": 2}) == pe.REPEATED_HINTS
    assert classify_behaviour("attempt", **{**kw, "is_correct": True, "reasoning_level": 4}) == pe.CORRECT_REASONED
    assert classify_behaviour("attempt", **{**kw, "is_correct": True, "reasoning_level": 2}) == pe.CORRECT_UNREASONED
    assert classify_behaviour("attempt", **{**kw, "is_correct": False, "attempts_on_problem": 1}) == pe.INCORRECT_FIRST
    assert classify_behaviour("attempt", **{**kw, "is_correct": False, "attempts_on_problem": 2}) == pe.INCORRECT_REPEATED
    assert classify_behaviour("reply", **{**kw, "is_correct": False, "word_count": 2}) == pe.SHORT_REPLY
    assert classify_behaviour("attempt", **{**kw, "is_correct": False, "attempts_on_problem": 1, "t": 0.9}) == pe.SLOW_RESPONSE
    assert classify_behaviour("checkin", **kw, stuck=True) == pe.STUCK


def test_replay_webcam_ablation_changes_nothing_when_webcam_absent():
    turns = [TurnSignals(e=0.33, h=0, t=0.2, behaviour=pe.INCORRECT_FIRST) for _ in range(4)]
    a = [d.support_level for d in replay(turns, CFG)]
    b = [d.support_level for d in replay(turns, CFG, drop_webcam=True)]
    assert a == b


# ---- signals ----

def test_signal_normalisation():
    hist = [PastTurn("attempt", 1, False, 1000), PastTurn("hint", 1, None, 500),
            PastTurn("attempt", 1, False, 2000), PastTurn("attempt", 1, False, 3000),
            PastTurn("attempt", 1, False, 4000)]
    assert errors_norm(hist) == 1.0               # 4 errors, capped at 3
    assert hints_norm(hist) == pytest.approx(1 / 3)
    assert consecutive_errors(hist, 1) == 4


def test_consecutive_errors_reset_by_correct_and_new_problem():
    hist = [PastTurn("attempt", 1, False, 1), PastTurn("attempt", 1, True, 1), PastTurn("attempt", 1, False, 1)]
    assert consecutive_errors(hist, 1) == 1
    assert consecutive_errors(hist + [PastTurn("attempt", 2, False, 1)], 2) == 1


def test_rt_norm():
    assert rt_norm(3000, [1000]) is None              # not enough history for a median
    assert rt_norm(1000, [1000, 1000]) == 0.0
    assert rt_norm(2000, [1000, 1000]) == 0.5
    assert rt_norm(9000, [1000, 1000]) == 1.0


def test_webcam_conf_overlap():
    windows = [(0, 10_000, 0.2), (10_000, 20_000, 0.6), (20_000, 30_000, 0.9)]
    assert webcam_conf(windows, 12_000, 18_000) == 0.6
    assert webcam_conf(windows, 5_000, 15_000) == pytest.approx(0.4)
    assert webcam_conf(windows, 40_000, 50_000) is None
