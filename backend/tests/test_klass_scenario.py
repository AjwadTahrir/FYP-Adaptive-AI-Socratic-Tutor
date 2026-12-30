"""Table 4.47 through the real API and database: one learner on "ha repeated two or more times", in both
versions of the tutor."""
import json

import pytest

from app.models import Decision, DiagnosisRow, LearnerEvent, MisconceptionState, Signal, SkillState
from app.services import learner_model

WRONG, RIGHT = "^ha{2,}$", "^(ha){2,}$"
DIAGNOSTIC = ("quantifier", "misconception", "diagnos", "scope", "{2,}", "target", "mastery", "struggle", "guided")


def play(klass, allocation):
    who = klass.to_practice(allocation)
    sid = klass.skip_to(who, "groups")["session_id"]
    out = [klass.turn(who, sid, 20, kind="attempt", pattern=WRONG),
           klass.turn(who, sid, 40, kind="hint"),
           klass.turn(who, sid, 30, kind="attempt", pattern=WRONG),
           klass.turn(who, sid, 30, kind="attempt", pattern=RIGHT)]
    return who, sid, out


def test_worked_example_with_diagnosis(klass):
    who, sid, out = play(klass, "AD")
    dec = klass.rows(Decision, Decision.decision_id)
    assert [(d.action, d.support_level, d.target_status) for d in dec] == [
        ("targeted_question", "guided", "new"), ("specific_hint", "guided", "new"),
        ("worked_example", "explain", "returned"), ("check_question", "guided", None)]
    assert [round(s.struggle_score, 2) for s in klass.rows(Signal, Signal.turn_id)][:3] == [0.17, 0.39, 0.33]
    dx = klass.rows(DiagnosisRow, DiagnosisRow.turn_id)
    assert [(d.misconception_id, d.repair) for d in dx] == [("quantifier_scope", RIGHT)] * 2
    assert out[0]["items"][0]["feedback"]["passed"] == 4 and out[0]["items"][0]["feedback"]["total"] == 6

    mark = out[0]["items"][-1]["annotation"]
    assert mark["pattern"][mark["start"]:mark["end"]] == "{2,}" and "repeat" in mark["note"]
    assert RIGHT not in json.dumps([t["text"] for o in out for t in o["items"]])

    # ---- the check question: no tutor, one submission
    assert out[-1]["phase"] == "check"
    check = klass.get(who, f"/sessions/{sid}/check")["problem"]
    assert check["title"] == "No, no, no" and "reference" not in json.dumps(check)
    klass.turn(who, sid, kind="hint", status=409)
    bad = klass.post(who, f"/sessions/{sid}/check", {"pattern": "^(no{2,}$"})
    assert bad["accepted"] is False                          # cannot run: may be corrected
    res = klass.post(who, f"/sessions/{sid}/check", {"pattern": "^(no){2,}$"})
    assert res["accepted"] and res["feedback"]["correct"]
    klass.post(who, f"/sessions/{sid}/check", {"pattern": "^(no){2,}$"}, status=409)

    ev = [e for e in klass.rows(LearnerEvent, LearnerEvent.event_id) if e.p_after is not None]
    assert [round(e.p_after, 3) for e in ev] == [0.146, 0.119, 0.251, 0.642]
    st = klass.rows(MisconceptionState)[0]
    assert (st.status, st.times_seen, st.last_help) == ("resolved", 2, "worked_example")
    assert klass.post(who, "/sessions", {"skill": "groups"})["problem"]["title"] == "Cat or dog"

    with klass.factory() as db:                              # the stored turns alone give the same model
        p, h = learner_model.rebuild(db, who)
    assert p == {"groups": klass.rows(SkillState)[0].p_known}
    assert (h["quantifier_scope"].status, h["quantifier_scope"].times_seen) == ("resolved", 2)


def test_same_learner_without_diagnosis(klass, monkeypatch):
    from app.llm import client as llm
    prompts, real = [], llm.complete

    async def spy(system, messages, **kw):
        prompts.append(system + json.dumps(messages))
        return await real(system, messages, **kw)
    monkeypatch.setattr(llm, "complete", spy)
    who, sid, out = play(klass, "BC")
    dec = klass.rows(Decision, Decision.decision_id)
    assert [d.action for d in dec] == ["guiding_question", "general_hint", "general_explanation", "check_question"]
    assert [d.support_level for d in dec] == ["guided", "guided", "explain", "guided"]      # same levels
    assert all(d.target is None and d.annotation is None for d in dec)
    assert [d.misconception_id for d in klass.rows(DiagnosisRow)] == ["quantifier_scope"] * 2   # recorded, not used
    assert klass.rows(MisconceptionState)[0].status == "repeated"        # no targeted help was shown

    learner_sees = json.dumps([[{k: v for k, v in t.items() if k not in ("pattern", "feedback")}
                                for t in o["items"]] for o in out]).lower()
    assert "annotation" not in learner_sees and not [w for w in DIAGNOSTIC if w in learner_sees]
    assert len(prompts) == 3
    for p in prompts:
        assert "FOCUS:" not in p and "MATERIAL:" not in p and "IDEA:" not in p and "BC" not in p and who not in p
        assert "struggle" not in p.lower() and "mastery" not in p.lower()


@pytest.mark.parametrize("allocation", ["AD", "BC"])
def test_learner_never_receives_staff_information(klass, allocation):
    who, sid, out = play(klass, allocation)
    seen = json.dumps(out + [klass.get(who, "/skills"), klass.get(who, "/progress"), klass.get(who, "/participants/me")])
    for secret in ("\"hahah\"", "\"ahaha\"", "quantifier_scope", "repair", "p_known", "struggle", "condition",
                   "reference", "allocation", "support_level", "expected"):
        assert secret not in seen, secret


def test_refused_replies_fall_back_and_do_not_count_as_help(klass, monkeypatch):
    from app.llm import client as llm

    async def leak(system, messages, **kw):
        return llm.LLMResult(f"Just write `{RIGHT}`.", "test")
    monkeypatch.setattr(llm, "complete", leak)
    who, sid, out = play(klass, "AD")
    dec = klass.rows(Decision, Decision.decision_id)
    assert [d.generation_status for d in dec] == ["fallback"] * 3 + ["fixed"]
    assert all(d.annotation is None for d in dec) and len(dec[0].drafts) == 2
    assert RIGHT not in json.dumps([[t["text"] for t in o["items"]] for o in out])
    st = klass.rows(MisconceptionState)[0]
    assert st.status == "repeated" and st.last_help is None
