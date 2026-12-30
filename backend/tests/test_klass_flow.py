"""The study flow of the revised design: stages, allocation, gating, checks, withdrawal and open use."""
import json
import random
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.course.regex import REGEX
from app.db import Base
from app.models import (Decision, DiagnosisRow, LearnerEvent, Participant, PolicyVersion, Problem, Session, SkillState,
                        Turn)
from app.services import klass_study, learner_model
from tests.klass_helpers import SKILLS


def test_stages_in_order(klass, monkeypatch):
    who = klass.join()
    stage = lambda: klass.get(who, "/participants/me")["stage"]  # noqa: E731
    assert stage() == "lesson"
    klass.get(who, "/tests/pre", 409)
    klass.post(who, "/sessions", {"skill": "classes"}, 409)
    klass.lessons(who)
    assert stage() == "pretest"
    klass.get(who, "/skills/classes/lesson", 409)            # no lesson beside a test
    klass.test(who, "pre")
    klass.post(who, "/sessions", {"skill": "groups"}, 409)   # fixed order
    for s in SKILLS:
        assert stage() == "session"
        sid = klass.post(who, "/sessions", {"skill": s})["session_id"]
        for i in range(3):
            out = klass.turn(who, sid, kind="skip")
        assert out["session_over"]
    assert stage() == "posttest"
    klass.get(who, "/skills/classes/lesson", 409)
    klass.post(who, f"/sessions/{sid}/turns", {"kind": "hint"}, 409)       # no tutoring during a test
    klass.test(who, "post")
    assert stage() == "survey"
    items = klass.get(who, "/surveys/items")
    assert len(items["TRUST"]) == 3 and "webcam" not in str(items).lower()
    klass.post(who, "/surveys", {"responses": [{"instrument": i, "item_no": x["item_no"], "value": "3"}
                                              for i in ("SUS", "UES", "TRUST") for x in items[i]]})
    assert stage() == "waiting"
    klass.get(who, "/tests/delayed", 403)
    monkeypatch.setattr(settings, "delayed_days", 0)
    assert stage() == "delayed"
    klass.test(who, "delayed")
    assert stage() == "done"


def test_allocation_is_balanced_in_every_block(klass):
    with klass.factory() as db:
        rng = random.Random(4)
        for i in range(1, 31):
            p = Participant(participant_id=f"S{i:03}", seq=i, form_order="ABC", design="klass")
            db.add(p)
            klass_study.allocate(db, p, rng)
            db.commit()
            if i % 6 == 0:
                t = klass_study.allocation_table(db)
                assert set(t["allocations"].values()) == {i // 6}
        assert all(v == {"diagnosis": 15, "struggle": 15} for v in t["per_skill"].values())
        # a withdrawal frees the place, and the next learner takes exactly that one
        gone = db.get(Participant, "S003")
        place = (gone.allocation_block, gone.skill_allocation)
        db.delete(gone)
        db.commit()
        p = Participant(participant_id="S099", seq=99, form_order="ABC", design="klass")
        klass_study.allocate(db, p, rng)
        assert (p.allocation_block, p.skill_allocation) == place


def test_versions_follow_the_allocation_and_stay_hidden(klass):
    who = klass.to_practice("AC")
    for s in SKILLS:
        klass.post(who, f"/sessions/{klass.post(who, '/sessions', {'skill': s})['session_id']}/end")
    assert [s.condition for s in klass.rows(Session, Session.session_id)] == ["diagnosis", "struggle"] * 2


def test_signals_start_again_with_each_skill(klass):
    who = klass.to_practice("AB")
    a = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    klass.turn(who, a, kind="attempt", pattern="^x$")
    klass.turn(who, a, kind="hint")
    klass.post(who, f"/sessions/{a}/end")
    b = klass.post(who, "/sessions", {"skill": "quantifiers"})
    assert b["items"] == []
    klass.turn(who, b["session_id"], kind="hint")
    d = klass.rows(Decision, Decision.decision_id)[-1]
    assert d.support_level == "guided"


def test_unrunnable_pattern_is_reported_but_not_counted(klass):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    out = klass.turn(who, sid, kind="attempt", pattern="^[a-z+$")
    assert out["items"][-1]["feedback"]["valid"] is False and "cannot run" in out["items"][-1]["feedback"]["text"]
    assert not klass.rows(Decision) and not klass.rows(SkillState) and not klass.rows(DiagnosisRow)
    slow = klass.turn(who, sid, kind="attempt", pattern="(a|a|b|b|c|c|d|d)*(a|a)*$x")   # runs: a wrong answer
    assert slow["items"][1]["feedback"]["correct"] is False


def test_correct_alone_asks_why_once_then_moves_on(klass):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    out = klass.turn(who, sid, kind="attempt", pattern="^[a-zA-Z]+$")
    assert out["solved"] and out["phase"] == "practice" and out["problem"]["position"] == 1
    klass.turn(who, sid, kind="attempt", pattern="^[a-zA-Z]+$", status=409)
    out = klass.turn(who, sid, kind="reply", message="ok")
    assert out["problem"]["position"] == 2 and out["items"] == []
    out = klass.turn(who, sid, kind="attempt", pattern=r"^[0-9]+\.[0-9]+$",
                     explanation="the class takes one or more digits and the backslash makes the full stop literal")
    assert out["problem"]["position"] == 3                   # clear reasoning: no question


def test_failed_check_keeps_the_misconception_open(klass):
    who = klass.to_practice("AD")
    sid = klass.skip_to(who, "groups")["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
    klass.turn(who, sid, kind="attempt", pattern="^(ha){2,}$")
    before = klass.rows(SkillState)[0].p_known
    res = klass.post(who, f"/sessions/{sid}/check", {"pattern": "^no{2,}$"})
    assert res["accepted"] and not res["feedback"]["correct"] and not res["session_over"]
    assert klass.rows(SkillState)[0].p_known < before
    with klass.factory() as db:
        assert learner_model.get_history(db, who, "quantifier_scope").status != "resolved"
        p, h = learner_model.rebuild(db, who)
        assert p["groups"] == db.get(SkillState, (who, "groups")).p_known
        assert h["quantifier_scope"] == learner_model.get_history(db, who, "quantifier_scope")


def test_missing_check_is_recorded(klass):
    with klass.factory() as db:
        db.scalars(select(Problem).where(Problem.key == "CD1")).one().active = False
        db.commit()
    who = klass.to_practice("AD")
    sid = klass.skip_to(who, "groups")["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
    out = klass.turn(who, sid, kind="attempt", pattern="^(ha){2,}$")
    assert out["phase"] == "practice" and out["problem"]["position"] == 2
    assert "no check question" in klass.rows(Decision, Decision.decision_id)[-1].basis


def test_policy_version_is_fixed_for_a_session(klass):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    with klass.factory() as db:
        for v in db.scalars(select(PolicyVersion).where(PolicyVersion.design == "klass")):
            v.active = False
        db.add(PolicyVersion(design="klass", weights={}, lower_threshold=.1, upper_threshold=.2, uses_diagnosis=False,
                             active=True, frozen=True))
        db.commit()
    klass.turn(who, sid, kind="attempt", pattern="^[a-z]+$")
    d = klass.rows(Decision)[0]
    assert d.action == "targeted_question" and d.policy_version_id == klass.rows(Session)[0].policy_version_id
    klass.post(who, f"/sessions/{sid}/end")
    klass.post(who, "/sessions", {"skill": "quantifiers"})
    s = klass.rows(Session, Session.session_id)
    assert s[1].policy_version_id != s[0].policy_version_id


def test_time_limit_applies_to_the_study_only(klass):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]

    def age(session_id, minutes):
        with klass.factory() as db:
            db.get(Session, session_id).started_at -= timedelta(minutes=minutes)
            db.commit()
    age(sid, 11)
    klass.turn(who, sid, kind="hint", status=409)
    assert klass.get(who, "/skills")["next"]["skill"] == "quantifiers"

    other = klass.join("class1")
    klass.post(other, "/lesson/complete", {"skill": "groups"})
    s = klass.post(other, "/sessions", {"skill": "groups"})
    assert s["ends_at"] is None
    age(s["session_id"], 500)
    klass.turn(other, s["session_id"], kind="hint")


def test_open_use_has_no_tests_and_shows_ideas(klass):
    who = klass.join("CLASS1")
    m = klass.get(who, "/skills")
    assert m["stage"] == "open" and m["next"]["kind"] == "lesson" and m["next"]["reason"]
    klass.get(who, "/tests/pre", 409)
    klass.post(who, "/sessions", {"skill": "groups"}, 409)       # the lesson comes first
    klass.post(who, "/lesson/complete", {"skill": "groups"})
    sid = klass.post(who, "/sessions", {"skill": "groups"})["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
    pr = klass.get(who, "/progress")
    assert pr["ideas"] == [{"skill": "groups", "idea": "What a quantifier repeats", "settled": False}]
    assert "0." not in json.dumps(pr)                            # no estimate


def test_study_progress_shows_no_diagnosis(klass):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^[a-z]+$")
    assert klass.get(who, "/progress")["ideas"] is None
    assert klass.get(who, "/skills")["next"]["reason"] is None


def test_diagnosis_failure_never_stops_the_learner(klass, monkeypatch):
    monkeypatch.setattr(REGEX, "diagnose", lambda *a, **k: 1 / 0)
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    assert klass.turn(who, sid, kind="attempt", pattern="^[a-z]+$")["items"][-1]["role"] == "tutor"
    d = klass.rows(DiagnosisRow)[0]
    assert d.is_unknown and d.reason == "error"


def test_withdrawal_removes_every_linked_row(klass, client):
    who = klass.to_practice("AD")
    sid = klass.skip_to(who, "groups")["session_id"]
    klass.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
    klass.turn(who, sid, kind="attempt", pattern="^(ha){2,}$")
    klass.post(who, f"/sessions/{sid}/check", {"pattern": "^(no){2,}$"})
    assert klass.rows(LearnerEvent)
    r = client.delete(f"/participants/{who}", headers=klass.h(who))
    assert r.status_code == 200
    keep = {"problems", "policy_versions", "skills", "misconceptions", "users", "problem_revisions"}
    with klass.factory() as db:
        for t in Base.metadata.sorted_tables:                # also covers tables that are added later
            if t.name not in keep:
                assert db.execute(select(t)).first() is None, t.name


def test_another_learner_cannot_use_a_session(klass):
    a, b = klass.to_practice("AB"), klass.to_practice("CD")
    sid = klass.post(a, "/sessions", {"skill": "classes"})["session_id"]
    klass.turn(b, sid, kind="hint", status=404)
    klass.get(b, f"/sessions/{sid}/check", 404)


@pytest.mark.parametrize("kind,body,status", [("attempt", {"pattern": " "}, 422), ("reply", {"message": ""}, 422),
                                              ("checkin", {"checkin": "good"}, 422)])
def test_empty_turns_are_refused(klass, kind, body, status):
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    klass.turn(who, sid, status=status, kind=kind, **body)
    assert not klass.rows(Turn)


@pytest.mark.parametrize("allocation", ["AB", "CD"])
def test_asks_after_every_three_turns_whether_the_learner_is_stuck(klass, allocation):
    """FR3-4, in both versions of the tutor. "Fine" is recorded, is no evidence and gets no reply."""
    who = klass.to_practice(allocation)
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    due = [klass.turn(who, sid, kind=k, **b)["checkin_due"]
           for k, b in (("attempt", {"pattern": "x"}), ("hint", {}), ("attempt", {"pattern": "y"}))]
    assert due == [False, False, True]
    assert klass.post(who, "/sessions", {"skill": "classes"})["checkin_due"] is True         # also after a reload
    before = len(klass.rows(Decision))
    out = klass.turn(who, sid, kind="checkin", checkin="fine")
    assert out["checkin_due"] is False and out["items"][-1]["kind"] == "fine" and len(klass.rows(Decision)) == before
    assert klass.turn(who, sid, kind="attempt", pattern="z")["checkin_due"] is False


def test_lessons_follow_the_fixed_order_in_the_study_only(klass):
    """FR2-6. Outside the study a learner may open any lesson."""
    who = klass.join()
    klass.get(who, "/skills/groups/lesson", 409)
    klass.post(who, "/lesson/complete", {"skill": "quantifiers"}, 409)
    for skill in ("classes", "quantifiers", "anchors", "groups"):
        klass.get(who, f"/skills/{skill}/lesson")
        klass.post(who, "/lesson/complete", {"skill": skill})
    klass.get(klass.join("CLASS1"), "/skills/groups/lesson")
