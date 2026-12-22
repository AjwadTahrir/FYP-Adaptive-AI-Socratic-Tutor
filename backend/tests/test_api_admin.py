import csv
import io
import zipfile

import pytest
from sqlalchemy import select

from app.auth import hash_password
from app.models import Decision, Participant, User
from tests.test_api_learner import H, answers, finish_lesson, join

GOOD_REASON = "The square brackets match any one of the five vowels anywhere in the string"


@pytest.fixture
def tokens(client, factory):
    with factory() as s:
        s.add_all([User(email="res@example.test", password_hash=hash_password("pw-r"), role="researcher"),
                   User(email="col@example.test", password_hash=hash_password("pw-c"), role="collaborator")])
        s.commit()
    r = client.post("/auth/login", json={"email": "RES@example.test", "password": "pw-r"}).json()
    c = client.post("/auth/login", json={"email": "col@example.test", "password": "pw-c"}).json()
    assert r["role"] == "researcher" and c["role"] == "collaborator"
    return {"r": {"Authorization": f"Bearer {r['token']}"}, "c": {"Authorization": f"Bearer {c['token']}"}}


def session_with_turns(client, factory, condition="adaptive", webcam=False, extra_hints=0):
    code = join(client, webcam_consent=webcam)
    client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A", False)})
    with factory() as s:
        s.get(Participant, code).condition = condition
        s.commit()
    finish_lesson(client, code)
    sid = client.post("/sessions", headers=H(code)).json()["session_id"]
    t0 = 1_700_000_000_000
    if webcam:
        client.post(f"/sessions/{sid}/webcam", headers=H(code),
                    json={"window_start": t0, "window_end": t0 + 60_000, "confusion_prob": 0.9})
    turns = [{"kind": "attempt", "pattern": "[a-z]"}, {"kind": "attempt", "pattern": "[abc]"},
             {"kind": "hint"}, {"kind": "reply", "message": "maybe only vowels then"},
             {"kind": "attempt", "pattern": "[aeiou]", "explanation": GOOD_REASON},
             {"kind": "attempt", "pattern": "\\d"}] + [{"kind": "hint"}] * extra_hints
    for i, t in enumerate(turns):
        t = {**t, "client_shown_at": t0 + i * 10_000, "client_submitted_at": t0 + i * 10_000 + 4000 * (i + 1)}
        assert client.post(f"/sessions/{sid}/turns", headers=H(code), json=t).status_code == 200
    return code, sid


def test_participant_list_and_researcher_withdrawal(client, tokens):
    a, b = join(client), join(client)
    assert client.get("/admin/participants", headers=tokens["c"]).status_code == 403
    rows = client.get("/admin/participants", headers=tokens["r"]).json()
    assert [r["participant_id"] for r in rows] == [b, a]                 # newest first
    assert rows[0]["stage"] == "pretest" and rows[0]["condition"] is None and rows[0]["joined_at"]
    assert set(rows[0]) == {"participant_id", "condition", "stage", "joined_at", "delayed_opens_at"}
    assert client.delete(f"/participants/{a}", headers=tokens["r"]).json() == {"withdrawn": True}
    assert [r["participant_id"] for r in client.get("/admin/participants", headers=tokens["r"]).json()] == [b]


def test_login_and_roles(client, tokens):
    assert client.post("/auth/login", json={"email": "res@example.test", "password": "nope"}).status_code == 401
    assert client.get("/auth/me", headers=tokens["c"]).json()["role"] == "collaborator"
    assert client.get("/admin/overview").status_code == 401
    assert client.get("/admin/overview", headers={"Authorization": "Bearer junk"}).status_code == 401
    for method, url in [("get", "/admin/overview"), ("get", "/admin/problems"), ("get", "/admin/policies"),
                        ("post", "/admin/decisions/sample"), ("get", "/admin/ratings/kappa"),
                        ("get", "/admin/export")]:
        assert getattr(client, method)(url, headers=tokens["c"]).status_code == 403, url
        assert getattr(client, method)(url, headers=tokens["r"]).status_code == 200, url
    assert client.get("/admin/decisions/sample", headers=tokens["c"]).status_code == 200


def test_overview(client, factory, tokens):
    session_with_turns(client, factory, "adaptive")
    join(client)
    o = client.get("/admin/overview", headers=tokens["r"]).json()
    assert o["participants"] == 2 and o["by_condition"]["adaptive"] == 1 and o["by_condition"]["unassigned"] == 1
    assert o["by_stage"] == {"session": 1, "pretest": 1} and o["sessions_started"] == 1
    assert o["sessions_completed"] == 0 and o["delayed_due"] == 0


def test_lesson_stage_in_overview_list_and_export(client, tokens):
    code = join(client)
    client.post("/tests/pre/attempts", headers=H(code), json={"answers": answers("A")})
    R = tokens["r"]
    assert client.get("/admin/overview", headers=R).json()["by_stage"] == {"lesson": 1}
    assert client.get("/admin/participants", headers=R).json()[0]["stage"] == "lesson"

    def exported():
        z = zipfile.ZipFile(io.BytesIO(client.get("/admin/export", headers=R).content))
        return next(csv.DictReader(io.StringIO(z.read("participants.csv").decode())))
    assert exported()["lesson_completed_at"] == ""
    finish_lesson(client, code)
    assert exported()["lesson_completed_at"] != ""


def test_problem_editor(client, tokens):
    R = tokens["r"]
    probs = client.get("/admin/problems?kind=tutor", headers=R).json()
    assert len(probs) == 12 and probs[0]["reference_solution"] == "[aeiou]"
    new = {"key": "P13", "topic": "anchors", "title": "Ends with ing", "prompt": "Match words ending in 'ing'.",
           "reference_solution": "ing$", "tests": [{"text": "sing", "match": True}, {"text": "singer", "match": False}],
           "hints": ["Use $"], "sort_order": 13}
    assert client.post("/admin/problems", headers=R, json={**new, "reference_solution": "ing"}).status_code == 422
    assert client.post("/admin/problems", headers=R,
                       json={**new, "tests": [{"text": "sing", "match": True}]}).status_code == 422
    r = client.post("/admin/problems", headers=R, json=new)
    assert r.status_code == 201
    pid = r.json()["problem_id"]
    assert client.post("/admin/problems", headers=R, json=new).status_code == 409
    r = client.put(f"/admin/problems/{pid}", headers=R, json={**new, "title": "Ends in ing"})
    assert r.json()["title"] == "Ends in ing"
    assert client.delete(f"/admin/problems/{pid}", headers=R).json()["active"] is False
    assert any(p["problem_id"] == pid and not p["active"] for p in client.get("/admin/problems", headers=R).json())
    pred = {"key": "TA9", "kind": "test", "form": "A", "item_no": 9, "item_type": "predict", "topic": "anchors",
            "prompt": "Which match ^a?", "reference_solution": "^a", "options": ["ab", "ba", "a"]}
    assert client.post("/admin/problems", headers=R, json=pred).json()["key_matches"] == ["ab", "a"]


def test_policy_versions_freeze_activate(client, factory, tokens):
    R = tokens["r"]
    assert client.post("/admin/policies", headers=R,
                       json={"weights": {"e": .3, "h": .3, "t": .3, "c": .5}, "lower": .3, "upper": .6}).status_code == 422
    assert client.post("/admin/policies", headers=R,
                       json={"weights": {"e": 1, "x": 1}, "lower": .3, "upper": .6}).status_code == 422
    assert client.post("/admin/policies", headers=R,
                       json={"weights": {"e": 1}, "lower": .7, "upper": .6}).status_code == 422
    v1 = client.post("/admin/policies", headers=R, json={"weights": {"e": .3, "h": .3, "t": .3, "c": .1},
                                                         "lower": .3, "upper": .6, "notes": "default"}).json()
    v2 = client.post("/admin/policies", headers=R, json={"weights": {"e": .5, "h": .5}, "lower": .2, "upper": .5}).json()
    assert v2["weights"] == {"e": .5, "h": .5, "t": 0.0, "c": 0.0}
    assert client.post(f"/admin/policies/{v1['version_id']}/activate", headers=R).status_code == 409
    client.post(f"/admin/policies/{v1['version_id']}/freeze", headers=R)
    client.post(f"/admin/policies/{v2['version_id']}/freeze", headers=R)
    client.post(f"/admin/policies/{v1['version_id']}/activate", headers=R)
    assert client.post(f"/admin/policies/{v2['version_id']}/activate", headers=R).json()["active"]
    active = [p["version_id"] for p in client.get("/admin/policies", headers=R).json() if p["active"]]
    assert active == [v2["version_id"]]
    session_with_turns(client, factory)                    # the tutor logs the active version
    with factory() as s:
        assert {d.policy_version_id for d in s.scalars(select(Decision))} == {v2["version_id"]}
    assert client.post("/admin/policies/999/freeze", headers=R).status_code == 404


def test_replay(client, factory, tokens):
    R = tokens["r"]
    # logged with the built-in defaults; the hints on problem 2 let the thresholds (not the overrides) decide
    session_with_turns(client, factory, "adaptive", webcam=True, extra_hints=3)
    session_with_turns(client, factory, "socratic")
    same = client.post("/admin/policies", headers=R, json={"weights": {"e": .3, "h": .3, "t": .3, "c": .1},
                                                           "lower": .3, "upper": .6}).json()
    r = client.post(f"/admin/policies/{same['version_id']}/replay", headers=R).json()
    assert r["sessions"] == 1 and r["decisions"] == 9 and r["changed"]["any"] == 0

    eager = client.post("/admin/policies", headers=R, json={"weights": {"e": .3, "h": .3, "t": .3, "c": .1},
                                                            "lower": .01, "upper": .02}).json()
    r = client.post(f"/admin/policies/{eager['version_id']}/replay", headers=R, json={"drop_webcam": True}).json()
    assert r["drop_webcam"] and r["changed"]["any"] > 0 and r["examples"]
    assert r["examples"][0]["new"]["level"] == "explain"

    r = client.post(f"/admin/policies/{same['version_id']}/replay", headers=R,
                    json={"conditions": ["socratic"]}).json()
    assert r["sessions"] == 1 and r["changed"]["mode"] > 0     # what adaptive would have done differently


def test_review_sample_ratings_and_kappa(client, factory, tokens):
    R, C = tokens["r"], tokens["c"]
    session_with_turns(client, factory, "direct")
    session_with_turns(client, factory, "adaptive")
    assert client.post("/admin/decisions/sample", headers=R, json={"n": 4, "seed": 1}).json() == {"added": 4, "sample_size": 4}
    assert client.post("/admin/decisions/sample", headers=R, json={"n": 100}).json()["sample_size"] == 12

    first = client.get("/admin/decisions/sample", headers=C).json()
    item = first["decision"]
    assert first["progress"] == {"rated": 0, "total": 12} and len(first["criteria"]) == 3
    keys = set(_all_keys(item))
    for hidden in ("condition", "reason", "support_level", "policy_version_id", "participant_id", "session_id"):
        assert hidden not in keys
    assert item["tutor_reply"] and item["decision"]["mode"] in ("ask", "explain") and item["signals"]

    crit = {"c1": "yes", "c2": "partly", "c3": "no"}
    did = item["decision_id"]
    assert client.post(f"/admin/decisions/{did}/ratings", headers=C,
                       json={"rating": "appropriate", "criteria": {"c1": "yes"}}).status_code == 422
    assert client.post(f"/admin/decisions/{did}/ratings", headers=C,
                       json={"rating": "great", "criteria": crit}).status_code == 422
    assert client.post(f"/admin/decisions/{did}/ratings", headers=C,
                       json={"rating": "appropriate", "criteria": crit, "comment": "ok"}).status_code == 201
    nxt = client.get("/admin/decisions/sample", headers=C).json()
    assert nxt["decision"]["decision_id"] != did and nxt["progress"]["rated"] == 1

    with factory() as s:
        ids = [d.decision_id for d in s.scalars(select(Decision).where(Decision.in_review_sample.is_(True)))]
        outside = s.scalars(select(Decision.decision_id).where(Decision.in_review_sample.is_(False))).first()
    assert outside is None
    labels = ["appropriate", "partly_appropriate", "not_appropriate"]
    for i, d in enumerate(ids):
        client.post(f"/admin/decisions/{d}/ratings", headers=C,
                    json={"rating": labels[i % 3], "criteria": crit})
        client.post(f"/admin/decisions/{d}/ratings", headers=R,
                    json={"rating": labels[i % 3] if i < 9 else labels[(i + 1) % 3], "criteria": crit})
    assert client.get("/admin/decisions/sample", headers=C).json()["decision"] is None
    k = client.get("/admin/ratings/kappa", headers=R).json()["pairs"]
    assert len(k) == 1 and k[0]["n"] == 12
    assert k[0]["rating"]["percent_agreement"] == 0.75 and 0 < k[0]["rating"]["kappa"] < 1
    assert k[0]["criteria"]["c1"]["kappa"] == 1.0


def test_rating_outside_sample(client, factory, tokens):
    session_with_turns(client, factory)
    with factory() as s:
        did = s.scalars(select(Decision.decision_id)).first()
    r = client.post(f"/admin/decisions/{did}/ratings", headers=tokens["c"],
                    json={"rating": "appropriate", "criteria": {"c1": "yes", "c2": "yes", "c3": "yes"}})
    assert r.status_code == 404


def test_export(client, factory, tokens):
    code, _ = session_with_turns(client, factory)
    r = client.get("/admin/export", headers=tokens["r"])
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = set(z.namelist())
    assert {"participants.csv", "turns.csv", "signals.csv", "decisions.csv", "scores.csv"} <= names
    assert "users.csv" not in names
    for n in names:
        assert "example.test" not in z.read(n).decode()
    scores = list(csv.DictReader(io.StringIO(z.read("scores.csv").decode())))
    assert scores[0]["participant_id"] == code and scores[0]["pre"] == "0.0" and scores[0]["delayed"] == ""
    turns = list(csv.DictReader(io.StringIO(z.read("turns.csv").decode())))
    assert len(turns) == 13              # opening + 6 learner + 6 tutor


def test_export_filename_readable_cross_origin(client, tokens):
    """The researcher screen runs on another origin and reads the zip name from Content-Disposition."""
    r = client.get("/admin/export", headers={**tokens["r"], "Origin": "http://localhost:5173"})
    assert r.status_code == 200
    assert "content-disposition" in r.headers.get("access-control-expose-headers", "").lower()


def _all_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _all_keys(v)
