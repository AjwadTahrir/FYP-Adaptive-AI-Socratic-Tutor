import inspect
import json
from datetime import timedelta

from sqlalchemy import func, select

from app import content, models
from app.auth import hash_password, make_token
from app.checker import matches_of
from app.models import Participant, Session, Signal, TestAttempt, User, now
from app.policy import engine as policy_engine
from app.services import tutor

PROFILE = dict(study_code="REGEX2027", consent=True, year_of_study=2, prior_experience="some Python",
               learning_preference="examples", webcam_consent=False)


def join(client, **kw):
    r = client.post("/participants", json={**PROFILE, **kw})
    assert r.status_code == 201, r.text
    return r.json()["participant_id"]


def H(code):
    return {"X-Participant": code}


def answers(form, correct=True):
    out = {}
    for it in content.TEST_FORMS[form]:
        if it["item_type"] == "write":
            out[it["item_no"]] = it["reference"] if correct else "zzz"
        else:
            out[it["item_no"]] = matches_of(it["pattern"], it["options"]) if correct else []
    return out


def no_keys(obj):
    s = json.dumps(obj)
    return all(k not in s for k in ('"key"', '"tests"', '"reference', '"answer_key"', '"hints"', '"pattern"'))


def stage(client, code):
    return client.get("/participants/me", headers=H(code)).json()["stage"]


def finish_lesson(client, code):
    r = client.post("/lesson/complete", headers=H(code))
    assert r.status_code == 200 and r.json() == {"stage": "pretest"}, r.text


def test_full_learner_flow(client, factory):
    assert client.post("/participants/check-code", json={"study_code": "nope"}).status_code == 403
    assert client.post("/participants/check-code", json={"study_code": "regex2027"}).status_code == 200
    assert client.post("/participants", json={**PROFILE, "consent": False}).status_code == 422
    assert client.post("/participants", json={**PROFILE, "study_code": "x"}).status_code == 403

    code = join(client)
    assert len(code) == 8 and stage(client, code) == "lesson"
    assert client.get("/participants/me", headers=H("NOPE")).status_code == 401
    assert client.post("/sessions", headers=H(code)).status_code == 409
    assert client.get("/tests/post", headers=H(code)).status_code == 409

    # lesson: neither the pre-test nor the session can start before it is finished
    assert client.get("/tests/pre", headers=H(code)).status_code == 409
    finish_lesson(client, code)
    assert stage(client, code) == "pretest"
    assert client.post("/sessions", headers=H(code)).status_code == 409

    # pre-test: form A for the first participant, no answer keys
    r = client.get("/tests/pre", headers=H(code))
    assert r.status_code == 200 and len(r.json()["items"]) == 8 and no_keys(r.json())
    assert r.json()["items"][0]["prompt"] == content.TEST_FORMS["A"][0]["prompt"]
    r = client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A")})
    assert r.status_code == 201 and "score" not in r.json() and "condition" not in r.json()
    assert r.json()["stage"] == "session"
    assert client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A")}).status_code == 409
    with factory() as s:
        p = s.get(Participant, code)
        assert p.condition in policy_engine.CONDITIONS and p.stratum == "high"
        assert s.scalar(select(TestAttempt.score).where(TestAttempt.participant_id == code)) == 8

    # tutoring session
    r = client.post("/sessions", headers=H(code))
    assert r.status_code == 201
    sid = r.json()["session_id"]
    assert r.json()["tutor_message"] == tutor.OPENING_MESSAGE and no_keys(r.json())
    assert client.post("/sessions", headers=H(code)).json()["session_id"] == sid     # resume
    r = client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "attempt", "pattern": "[a-z]"})
    assert r.status_code == 200 and r.json()["feedback"]["text"] == "6 of 8 tests passed" and no_keys(r.json())
    assert client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "dance"}).status_code == 422
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code),
                       json={"window_start": 1, "window_end": 10_001}).status_code == 409   # no consent
    r = client.post(f"/sessions/{sid}/end", headers=H(code))
    assert r.json()["stage"] == "posttest"
    assert client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "hint"}).status_code == 409
    assert client.post("/sessions", headers=H(code)).status_code == 409

    # post-test: form B
    r = client.get("/tests/post", headers=H(code))
    assert r.json()["items"][0]["prompt"] == content.TEST_FORMS["B"][0]["prompt"]
    assert client.post("/tests/post/attempts", headers=H(code), json={"answers": answers("B", False)}).status_code == 201
    assert stage(client, code) == "survey"

    # questionnaire
    items = client.get("/surveys/items").json()
    assert len(items["SUS"]) == 10 and len(items["UES"]) == 12 and len(items["TRUST"]) == 4
    full = ([{"instrument": "SUS", "item_no": i, "value": "4"} for i in range(1, 11)]
            + [{"instrument": "UES", "item_no": i, "value": "3"} for i in range(1, 13)]
            + [{"instrument": "TRUST", "item_no": i, "value": "5"} for i in range(1, 5)]
            + [{"instrument": "OPEN", "item_no": 1, "value": "When it explained the anchors."}])
    r = client.post("/surveys", headers=H(code), json={"responses": full[:5]})
    assert r.status_code == 422 and "missing" in r.json()["detail"]
    bad = full[:-1] + [{"instrument": "SUS", "item_no": 1, "value": "9"}]
    assert client.post("/surveys", headers=H(code), json={"responses": bad}).status_code == 422
    r = client.post("/surveys", headers=H(code), json={"responses": full})
    assert r.status_code == 201 and r.json()["stage"] == "waiting" and r.json()["delayed_opens_at"]

    # delayed test: refused before 7 days, then form C
    r = client.get("/tests/delayed", headers=H(code))
    assert r.status_code == 403 and "opens" in r.json()["detail"]
    with factory() as s:
        s.get(Participant, code).session1_completed_at = now() - timedelta(days=7, minutes=1)
        s.commit()
    assert stage(client, code) == "delayed"
    r = client.get("/tests/delayed", headers=H(code))
    assert r.json()["items"][0]["prompt"] == content.TEST_FORMS["C"][0]["prompt"]
    assert client.post("/tests/delayed/attempts", headers=H(code), json={"answers": answers("C")}).status_code == 201
    assert stage(client, code) == "done"

    # withdraw deletes every linked row
    assert client.delete(f"/participants/{code}", headers=H("OTHER")).status_code == 401
    assert client.delete(f"/participants/{code.lower()}", headers=H(code)).json() == {"withdrawn": True}
    with factory() as s:
        for table in models.Base.metadata.sorted_tables:
            if table.name not in ("problems", "policy_versions", "users"):
                assert s.scalar(select(func.count()).select_from(table)) == 0, table.name


def test_form_order_by_sequence(client, factory):
    codes = [join(client) for _ in range(4)]
    with factory() as s:
        assert [s.get(Participant, c).form_order for c in codes] == ["ABC", "BCA", "CAB", "ABC"]


def test_assignment_is_balanced_within_strata(client, factory):
    low = [join(client) for _ in range(6)]
    high = [join(client) for _ in range(3)]
    for c in low + high:
        finish_lesson(client, c)
    for c in low:
        client.post("/tests/pre/attempts", headers=H(c), json={"answers": answers("A", False)})
    for c in high:
        form = client.get("/tests/pre", headers=H(c)).json()["items"][0]["prompt"]
        f = next(k for k, v in content.TEST_FORMS.items() if v[0]["prompt"] == form)
        client.post("/tests/pre/attempts", headers=H(c), json={"answers": answers(f)})
    with factory() as s:
        def counts(codes):
            cs = [s.get(Participant, c).condition for c in codes]
            return sorted(cs.count(k) for k in policy_engine.CONDITIONS)
        assert counts(low) == [2, 2, 2] and counts(high) == [1, 1, 1]
        assert {s.get(Participant, c).stratum for c in low} == {"low"}


def _in_session(client, **kw):
    code = join(client, **kw)
    finish_lesson(client, code)
    client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A")})
    return code, client.post("/sessions", headers=H(code)).json()["session_id"]


def test_webcam_windows_and_off_switch(client, factory):
    code, sid = _in_session(client, webcam_consent=True)
    t0 = 1_700_000_000_000
    win = {"window_start": t0, "window_end": t0 + 10_000, "confusion_prob": 0.7, "disengaged_prob": 0.2, "face_ratio": 0.9}
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code), json=win).status_code == 201
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code),
                       json={**win, "window_end": t0 + 120_000}).status_code == 422
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code), json={**win, "confusion_prob": 1.5}).status_code == 422
    turn = {"kind": "reply", "message": "I think brackets", "client_shown_at": t0, "client_submitted_at": t0 + 5000}
    client.post(f"/sessions/{sid}/turns", headers=H(code), json=turn)
    assert client.post(f"/sessions/{sid}/webcam/off", headers=H(code)).json() == {"webcam_enabled": False}
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code), json=win).status_code == 409
    client.post(f"/sessions/{sid}/turns", headers=H(code), json=turn)
    with factory() as s:
        sigs = list(s.scalars(select(Signal).order_by(Signal.turn_id)))
        assert sigs[0].webcam_conf == 0.7 and sigs[1].webcam_conf is None


def test_webcam_window_without_face_leaves_c_missing(client, factory):
    """The browser sends face_ratio only when too few frames had a face: no probabilities, so c is missing."""
    code, sid = _in_session(client, webcam_consent=True)
    t0 = 1_700_000_000_000
    win = {"window_start": t0, "window_end": t0 + 10_000, "confusion_prob": None, "disengaged_prob": None, "face_ratio": 0.1}
    assert client.post(f"/sessions/{sid}/webcam", headers=H(code), json=win).status_code == 201
    turn = {"kind": "reply", "message": "I think brackets", "client_shown_at": t0, "client_submitted_at": t0 + 5000}
    client.post(f"/sessions/{sid}/turns", headers=H(code), json=turn)
    with factory() as s:
        assert s.scalars(select(Signal)).one().webcam_conf is None


def test_session_belongs_to_participant(client):
    code, sid = _in_session(client)
    other = join(client)
    assert client.post(f"/sessions/{sid}/turns", headers=H(other), json={"kind": "hint"}).status_code == 404


def test_session_closed_when_time_is_up(client, factory):
    code, sid = _in_session(client)
    with factory() as s:
        s.get(Session, sid).started_at = now() - timedelta(minutes=40)
        s.commit()
    assert stage(client, code) == "posttest"


def test_researcher_can_withdraw_collaborator_cannot(client, factory):
    code = join(client)
    with factory() as s:
        r = User(email="r@x", password_hash=hash_password("pw"), role="researcher")
        c = User(email="c@x", password_hash=hash_password("pw"), role="collaborator")
        s.add_all([r, c])
        s.commit()
        rt, ct = make_token(r), make_token(c)
    assert client.delete(f"/participants/{code}", headers={"Authorization": f"Bearer {ct}"}).status_code == 403
    assert client.delete(f"/participants/{code}", headers={"Authorization": f"Bearer {rt}"}).status_code == 200
    assert client.delete(f"/participants/{code}", headers={"Authorization": f"Bearer {rt}"}).status_code == 404


def test_test_scores_never_reach_the_policy():
    """FR2-7: the tutor service and the policy never read test attempts."""
    for mod in (tutor, policy_engine):
        src = inspect.getsource(mod)
        assert "TestAttempt" not in src and "test_attempts" not in src


def test_resume_returns_the_conversation(client):
    code, sid = _in_session(client)
    client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "attempt", "pattern": "[a-z]", "explanation": "letters"})
    client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "hint"})
    client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "skip"})
    r = client.post("/sessions", headers=H(code))
    hist = r.json()["history"]
    assert no_keys(r.json())
    assert hist[0] == {"role": "tutor", "text": tutor.OPENING_MESSAGE}
    learner = [m for m in hist if m["role"] == "learner"]
    assert learner[0]["attempt"] == "[a-z]" and learner[0]["text"] == "letters"
    assert learner[0]["feedback"]["text"] == "6 of 8 tests passed"
    assert [m["text"] for m in learner[1:]] == ["Can I have a hint?", "Next problem, please."]
    assert hist[-2]["text"] == tutor.SKIP_MESSAGE
    assert hist[-1]["role"] == "system" and hist[-1]["text"].startswith("Problem 2 of ")


def test_second_turn_while_one_is_running_is_refused(client, monkeypatch):
    code, sid = _in_session(client)

    class Busy:
        def locked(self):
            return True
    monkeypatch.setattr(tutor, "session_lock", lambda _sid: Busy())
    r = client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "hint"})
    assert r.status_code == 409 and "still being answered" in r.json()["detail"]


def test_join_retries_when_seq_is_taken(client, monkeypatch, factory):
    from app.services import study
    first = join(client)
    real = study.next_seq
    calls = []

    def stale(db):                 # the first read misses the participant who joined a moment earlier
        calls.append(1)
        return 1 if len(calls) == 1 else real(db)
    monkeypatch.setattr(study, "next_seq", stale)
    second = join(client)
    with factory() as s:
        assert s.get(Participant, first).seq == 1 and s.get(Participant, second).seq == 2
    assert len(calls) == 2


def test_resume_keeps_a_due_checkin(client):
    code, sid = _in_session(client)
    for _ in range(tutor.settings.checkin_every - 1):
        client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "hint"})
        assert client.post("/sessions", headers=H(code)).json()["checkin_due"] is False
    r = client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "hint"})
    assert r.json()["checkin_due"] is True
    assert client.post("/sessions", headers=H(code)).json()["checkin_due"] is True
    client.post(f"/sessions/{sid}/turns", headers=H(code), json={"kind": "checkin", "checkin": "fine"})
    assert client.post("/sessions", headers=H(code)).json()["checkin_due"] is False


def test_screens_know_the_codes_in_the_logs():
    """The staff screens turn codes into names. A code without a name would show an empty cell.
    (Until the Klass redesign this test compared the action texts with the tutor screen, which is gone.)"""
    import re
    from pathlib import Path
    from app.course.registry import COURSES
    from app.policy import klass as k
    src = Path(__file__).resolve().parents[2] / "frontend" / "src"
    js = (src / "admin" / "labels.js").read_text(encoding="utf-8")

    def keys(name):
        return set(re.findall(r"(\w+): \"", re.search(rf"const {name} = \{{(.*?)\}};", js, re.S).group(1)))
    assert keys("ACTIONS") == {*k.TARGETED, k.GUIDING_QUESTION, k.GENERAL_HINT, k.GENERAL_EXPLANATION, k.ASK_WHY,
                               k.CHECK_QUESTION, k.NEXT_PROBLEM}
    assert keys("CONDITIONS") == set(k.CONDITIONS)
    assert keys("LEVELS") == {k.INDEPENDENT, k.GUIDED, k.EXPLAIN}
    # the names of skills come from the server, and each course of the server has its screens
    assert "SKILLS" not in js
    registry = (src / "courses" / "index.js").read_text(encoding="utf-8")
    assert set(re.search(r"const COURSES = \{(.*?)\};", registry).group(1).replace(" ", "").split(",")) == set(COURSES)
    for c in COURSES.values():
        ui = (src / "courses" / c.course / "index.js").read_text(encoding="utf-8")
        assert set(re.findall(r"(\w+): \[", re.search(r"signs: \{(.*?)\},", ui).group(1))) == {s.code for s in c.skills}
    assert keys("STATUSES") == {"ok", "regenerated", "fallback", "fixed"}
    assert keys("KINDS") >= {"attempt", "hint", "stuck", "reply", "skip", "check"}
    practice = (src / "learner" / "Practice.jsx").read_text(encoding="utf-8")
    assert "hint:" in practice and "stuck:" in practice            # shown as quiet notes under "Earlier"
