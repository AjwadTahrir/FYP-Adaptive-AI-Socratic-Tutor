import asyncio
import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.llm import client as llm
from app.models import Decision, Session, Signal, Turn, WebcamWindow, now
from app.services import tutor
from app.services.tutor import TurnError, TurnIn

GOOD_REASON = "The square brackets match any one of the five vowels anywhere in the string"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def start(db, make_participant):
    def go(condition="adaptive", webcam=False):
        p = make_participant(condition, webcam)
        sess, out = tutor.start_session(db, p)
        return p, sess, out
    return go


def turn(db, sess, p, **kw):
    return run(tutor.handle_turn(db, sess, p, TurnIn(**kw)))


def decisions(db):
    return list(db.scalars(select(Decision).order_by(Decision.decision_id)))


def no_keys(obj):
    s = json.dumps(obj)
    return all(k not in s for k in ('"reference', '"tests"', '"hints"', '"answer_key"', "[aeiou]"))


def test_start_session_opening_and_no_keys(db, start):
    p, sess, out = start()
    assert out["tutor_message"] == tutor.OPENING_MESSAGE
    assert out["problem"]["position"] == 1 and out["problem"]["total"] == 12
    assert no_keys(out)


def test_start_requires_condition(db, make_participant):
    p = make_participant(condition=None)
    with pytest.raises(TurnError):
        tutor.start_session(db, p)


def test_correct_reasoned_challenges_and_advances(db, start):
    p, sess, _ = start()
    out = turn(db, sess, p, kind="attempt", pattern="[aeiou]", explanation=GOOD_REASON)
    assert out["feedback"]["text"] == "8 of 8 tests passed"
    assert out["problem"]["position"] == 2 and no_keys(out)
    d = decisions(db)[0]
    assert (d.action, d.mode, d.generation_status) == ("challenge", "ask", "ok")
    assert d.reply_turn_id and d.llm_model == "mock" and d.policy_version_id is None
    sig = db.get(Signal, d.turn_id)
    assert sig.behaviour == "correct_reasoned" and sig.quality == 3 and sig.quality_source == "llm"
    assert sig.new_problem and sess.problems_solved == 1


def test_why_cap_advances_instead_of_asking_twice(db, start):
    p, sess, _ = start()
    turn(db, sess, p, kind="attempt", pattern="[aeiou]")          # no explanation -> level 1
    assert decisions(db)[-1].action == "ask_why"
    assert db.get(Signal, decisions(db)[-1].turn_id).quality_source == "none"
    out = turn(db, sess, p, kind="reply", message="it works")     # reply carries the correct attempt
    d = decisions(db)[-1]
    assert (d.action, d.mode, d.reason) == ("challenge", "ask", "why_cap")
    assert out["problem"]["position"] == 2


def test_two_errors_override_in_adaptive_only(db, start, make_participant):
    p, sess, _ = start("adaptive")
    turn(db, sess, p, kind="attempt", pattern="[a-z]")
    turn(db, sess, p, kind="attempt", pattern="[abc]")
    d = decisions(db)
    assert d[0].action == "guiding_question" and d[1].action == "explain_then_check"
    assert d[1].reason == "override" and d[1].mode == "explain"

    p2 = make_participant("socratic", code="P0002")
    s2, _ = tutor.start_session(db, p2)
    turn(db, s2, p2, kind="attempt", pattern="[a-z]")
    turn(db, s2, p2, kind="attempt", pattern="[abc]")
    d = decisions(db)[-1]
    assert d.mode == "ask" and d.action == "guiding_question"
    assert db.get(Signal, d.turn_id).struggle_score is not None     # still computed and logged


def test_direct_gives_solution(db, start):
    p, sess, _ = start("direct")
    out = turn(db, sess, p, kind="attempt", pattern="[a-z]")
    d = decisions(db)[-1]
    assert (d.action, d.mode, d.generation_status) == ("direct_answer", "explain", "ok")
    assert "`[aeiou]`" in out["tutor_message"] and "<solution>" not in out["tutor_message"]
    out = turn(db, sess, p, kind="attempt", pattern="[aeiou]")
    assert decisions(db)[-1].action == "explain_why_it_works" and out["problem"]["position"] == 2


def test_checkins(db, start):
    p, sess, _ = start("adaptive")
    out = turn(db, sess, p, kind="checkin", checkin="fine")
    assert out["tutor_message"] is None and not decisions(db)
    turn(db, sess, p, kind="checkin", checkin="stuck")
    d = decisions(db)[-1]
    assert (d.action, d.reason) == ("explain_then_check", "override")
    assert db.get(Signal, d.turn_id).self_report == "stuck"


def test_stuck_in_socratic_asks(db, make_participant):
    p = make_participant("socratic")
    sess, _ = tutor.start_session(db, p)
    run(tutor.handle_turn(db, sess, p, TurnIn(kind="checkin", checkin="stuck")))
    d = decisions(db)[-1]
    assert (d.action, d.mode) == ("simpler_question", "ask")


def test_skip_moves_on_without_decision(db, start):
    p, sess, _ = start()
    out = turn(db, sess, p, kind="skip")
    assert out["tutor_message"] == tutor.SKIP_MESSAGE and out["problem"]["position"] == 2
    assert not decisions(db)


def test_leak_regenerates_then_falls_back(db, start, monkeypatch):
    p, sess, _ = start()
    leaky = llm.LLMResult("Try `[aeiou]` and see. Keep going!", "stub", 10, 10, 5)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: _async(leaky))
    out = turn(db, sess, p, kind="hint")
    d = decisions(db)[-1]
    assert d.action == "give_hint" and d.generation_status == "fallback"
    assert "try1: reveals the answer" in d.generation_issues and "try2" in d.generation_issues
    assert d.tokens_in == 20
    assert db.get(Turn, d.reply_turn_id).flagged
    assert "[aeiou]" not in out["tutor_message"]

    replies = iter([leaky, llm.LLMResult("Which characters count as vowels? Keep going!", "stub", 1, 1, 1)])
    monkeypatch.setattr(llm, "complete", lambda *a, **k: _async(next(replies)))
    turn(db, sess, p, kind="hint")
    d = decisions(db)[-1]
    assert d.generation_status == "regenerated" and not db.get(Turn, d.reply_turn_id).flagged


def test_llm_error_falls_back(db, start, monkeypatch):
    p, sess, _ = start()

    async def boom(*a, **k):
        raise llm.LLMError("network down")
    monkeypatch.setattr(llm, "complete", boom)
    out = turn(db, sess, p, kind="attempt", pattern="[aeiou]", explanation=GOOD_REASON)
    d = decisions(db)[-1]
    assert d.generation_status == "fallback" and "network down" in d.generation_issues
    assert db.get(Signal, d.turn_id).quality_source == "heuristic"
    assert out["tutor_message"]


def test_learner_pattern_may_be_quoted_back(db, start, monkeypatch):
    p, sess, _ = start()
    turn(db, sess, p, kind="attempt", pattern="[aeiou]")      # ask_why
    quoting = llm.LLMResult("Your `[aeiou]` passes. Why does it work? Keep going!", "stub", 1, 1, 1)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: _async(quoting))
    # a correct reply with good reasoning -> challenge; quoting the learner's own pattern is allowed
    turn(db, sess, p, kind="reply", message="because " + GOOD_REASON)
    assert decisions(db)[-1].generation_status == "ok"


def test_session_completes_after_last_problem(db, start):
    p, sess, _ = start()
    last = tutor.tutor_problems(db)[-1]
    sess.current_problem_id = last.problem_id
    db.commit()
    out = turn(db, sess, p, kind="attempt", pattern=last.reference_solution, explanation=GOOD_REASON)
    assert out["session_over"] and out["end_reason"] == "completed" and out["problem"] is None
    assert sess.ended_at is not None
    with pytest.raises(TurnError) as e:
        turn(db, sess, p, kind="hint")
    assert e.value.status == 409


def test_session_ends_when_time_is_up(db, start):
    p, sess, _ = start()
    sess.started_at = now() - timedelta(minutes=30)
    db.commit()
    out = turn(db, sess, p, kind="hint")
    assert out["session_over"] and out["end_reason"] == "time_up" and out["tutor_message"]


def test_checkin_due_every_three_policy_turns(db, start):
    p, sess, _ = start()
    dues = [turn(db, sess, p, kind="hint")["checkin_due"] for _ in range(3)]
    assert dues == [False, False, True]
    assert not turn(db, sess, p, kind="checkin", checkin="fine")["checkin_due"]


def test_response_time_and_webcam_signals(db, start):
    p, sess, _ = start(webcam=True)
    t0 = 1_700_000_000_000
    db.add(WebcamWindow(session_id=sess.session_id, window_start=t0, window_end=t0 + 10_000, confusion_prob=0.8))
    db.add(WebcamWindow(session_id=sess.session_id, window_start=t0 + 50_000, window_end=t0 + 60_000, confusion_prob=0.1))
    db.commit()
    for ms in (10_000, 10_000):
        turn(db, sess, p, kind="reply", message="thinking about it now", client_shown_at=t0, client_submitted_at=t0 + ms)
    turn(db, sess, p, kind="reply", message="still thinking about it", client_shown_at=t0, client_submitted_at=t0 + 30_000)
    sigs = [db.get(Signal, d.turn_id) for d in decisions(db)]
    assert sigs[0].rt_norm is None and sigs[1].rt_norm is None
    assert sigs[2].rt_norm == 1.0                        # 3x the median
    assert sigs[0].webcam_conf == 0.8                    # only the overlapping window
    assert sigs[2].webcam_conf == pytest.approx(0.8)


def test_invalid_turns(db, start):
    p, sess, _ = start()
    for kw in (dict(kind="dance"), dict(kind="attempt", pattern="  "), dict(kind="checkin", checkin="meh")):
        with pytest.raises(TurnError):
            turn(db, sess, p, **kw)


def test_invalid_pattern_feedback(db, start):
    p, sess, _ = start()
    out = turn(db, sess, p, kind="attempt", pattern="([a-z")
    assert not out["feedback"]["valid"] and "valid" in out["feedback"]["text"]


async def _async(x):
    return x


def test_labelling_filter_catches_common_phrasings():
    from app.llm import verify
    bad = ["You don't seem to understand anchors.", "It looks like you're a bit confused here.",
           "You seem stuck on this one.", "You're having trouble with quantifiers.",
           "You haven't understood character classes yet.", "I think you misunderstood the task.",
           "Your confusion is normal.", "You still don't get it.", "You appear to be struggling."]
    ok = ["Good start: your pattern matches the first two strings.", "Many people find anchors tricky at first.",
          "Do you know what `^` does?", "If you get stuck, ask for a hint.", "You understand the idea of a class.",
          "Let's look at what gets matched by `a+`."]
    assert all(verify.labels_learner(t) for t in bad), [t for t in bad if not verify.labels_learner(t)]
    assert not any(verify.labels_learner(t) for t in ok), [t for t in ok if verify.labels_learner(t)]
