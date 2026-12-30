"""Roles, class view, problem editor, inspector, replay, Study 1 and 2, export."""
import asyncio
import csv
import io
import json
import zipfile

import pytest

from app.auth import hash_password
from app.models import Decision, PolicyReply, Problem, ProblemRevision, User
from app.services import research

HASH = hash_password("pw")


@pytest.fixture
def staff(klass, client):
    with klass.factory() as db:
        for role in ("researcher", "collaborator", "lecturer"):
            db.add(User(email=f"{role}@example.test", password_hash=HASH, role=role))
        db.commit()

    def call(role, method, path, body=None, status=200):
        if role not in call.tokens:
            r = client.post("/auth/login", json={"email": f"{role}@example.test", "password": "pw"})
            call.tokens[role] = {"Authorization": f"Bearer {r.json()['token']}"}
        r = client.request(method, path, headers=call.tokens[role], json=body)
        assert r.status_code == status, (path, r.status_code, r.text)
        return r.json() if "json" in r.headers.get("content-type", "") else r.content
    call.tokens = {}
    return call


def wrong_answers(klass, n, allocation="AD", pattern="^ha{2,}$"):
    for _ in range(n):
        who = klass.to_practice(allocation)
        sid = klass.skip_to(who, "groups")["session_id"]
        klass.turn(who, sid, kind="attempt", pattern=pattern)
        klass.turn(who, sid, kind="attempt", pattern=pattern)
    return who, sid


def test_roles(klass, staff, client):
    for path in ("/admin/klass/overview", "/admin/decisions", "/admin/study1/report", "/admin/export", "/admin/participants"):
        assert client.get(path).status_code == 401
        staff("lecturer", "GET", path, status=403)
        staff("collaborator", "GET", path, status=403)
        staff("researcher", "GET", path)
    staff("collaborator", "GET", "/lecturer/misconceptions", status=403)
    staff("collaborator", "GET", "/admin/problems", status=403)
    staff("lecturer", "GET", "/admin/study1/next", status=403)
    kinds = {p["kind"] for p in staff("lecturer", "GET", "/admin/problems")}
    assert kinds == {"practice", "check"}                        # never the test forms
    test_item = next(p for p in staff("researcher", "GET", "/admin/problems?kind=test"))
    staff("lecturer", "DELETE", f"/admin/problems/{test_item['problem_id']}", status=403)
    who = klass.join()
    assert client.get("/admin/decisions", headers=klass.h(who)).status_code == 401


def test_class_view_hides_small_groups(klass, staff):
    wrong_answers(klass, 4)
    row = next(r for r in staff("lecturer", "GET", "/lecturer/misconceptions")["misconceptions"] if r["code"] == "quantifier_scope")
    assert row["learners"] is None and row["of"] is None
    d = staff("lecturer", "GET", "/lecturer/misconceptions/quantifier_scope")
    assert d["learners"] is None and d["returned"] is None and d["problems"]
    who, _ = wrong_answers(klass, 1)
    view = staff("lecturer", "GET", "/lecturer/misconceptions?skill=groups")
    assert view["misconceptions"][0] | {} == {"code": "quantifier_scope", "name": "Quantifier scope", "skill": "groups",
                                              "skill_name": "Groups and alternation", "learners": 5, "of": 5}
    assert who not in json.dumps(view)


def problem(**kw):
    return {"key": "NEW1", "kind": "practice", "skill": "groups", "topic": "Groups", "title": "Bye bye",
            "prompt": "Match “bye” two or more times and nothing else.", "reference_solution": "^(bye){2,}$",
            "tests": [{"text": "byebye", "match": True}, {"text": "bye", "match": False}],
            "examples": ["byebye"], "expected": ["quantifier_scope", "anchor"], **kw}


def test_problem_editor_asks_for_missing_strings(klass, staff):
    r = staff("lecturer", "POST", "/admin/problems", problem(), 422)
    assert "passes every test string" in r["detail"] and "Add '" in r["detail"]
    chk = staff("lecturer", "POST", "/admin/problems/check-strings",
                {"reference_solution": "^(bye){2,}$", "tests": problem()["tests"]})
    assert chk["reference_ok"] and any(not p["rejected"] for p in chk["patterns"])
    tests = problem()["tests"] + [{"text": x, "match": False} for x in ("byee", "byebyex", "xbyebye")]
    staff("lecturer", "POST", "/admin/problems", problem(tests=tests), 201)
    bad = staff("lecturer", "POST", "/admin/problems/check-strings",
                {"reference_solution": "^(bye{2,}$", "tests": tests})
    assert not bad["reference_ok"] and bad["patterns"] == []


def test_answered_problem_keeps_its_earlier_content(klass, staff):
    wrong_answers(klass, 1)
    p = next(p for p in staff("lecturer", "GET", "/admin/problems?kind=practice") if p["key"] == "PD1")
    body = {**p, "prompt": "A new wording.", "tests": p["tests"] + [{"text": "haa", "match": False}]}
    out = staff("lecturer", "PUT", f"/admin/problems/{p['problem_id']}", body)
    assert out["revision"] == 2
    rev = klass.rows(ProblemRevision)[0]
    assert rev.revision == 1 and rev.content["prompt"] == p["prompt"]


def test_inspector_shows_the_whole_trace(klass, staff):
    wrong_answers(klass, 1)
    page = staff("researcher", "GET", "/admin/decisions?search=ha%7B2&condition=diagnosis&size=1")
    assert page["total"] == 2 and len(page["items"]) == 1
    t = staff("researcher", "GET", f"/admin/decisions/{page['items'][0]['decision_id']}/trace")
    assert t["diagnosis"]["name"] == "Quantifier scope" and t["diagnosis"]["repair"] == "^(ha){2,}$"
    assert t["policy"]["action"] == "worked_example" and t["policy"]["target_status"] == "repeated"
    assert [r["as_expected"] for r in t["learner"]["tests"]].count(True) == 4
    assert t["generation"]["drafts"][0]["issues"] == [] and t["generation"]["delivered"]
    assert {e["kind"] for e in t["learner_model"]} == {"answer", "seen", "helped"}
    assert t["previous"] and t["next"] is None


def test_replay_with_and_without_diagnosis(klass, staff):
    wrong_answers(klass, 2)
    pv = next(p for p in staff("researcher", "GET", "/admin/policies") if p["design"] == "klass")
    path = f"/admin/klass/policies/{pv['version_id']}/replay"
    same = staff("researcher", "POST", path, {"use_diagnosis": True})
    assert (same["decisions"], same["level_changes"], same["action_changes"]) == (4, 0, 0)     # reproducible
    other = staff("researcher", "POST", path, {"use_diagnosis": False})
    assert (other["level_changes"], other["action_changes"]) == (0, 4)       # same levels, general help
    new = staff("researcher", "POST", "/admin/klass/policies", {"lower": .1, "upper": .2, "bkt": {"slip": .2}}, 201)
    who = klass.to_practice("AB")
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    for _ in range(2):                                   # S = 0.17, then 0.22
        klass.turn(who, sid, kind="hint")
    r = staff("researcher", "POST", f"/admin/klass/policies/{new['version_id']}/replay", {})
    assert r["level_changes"] == 1 and r["examples"][0]["old"]["level"] == "independent"
    staff("researcher", "POST", f"/admin/policies/{new['version_id']}/activate", status=409)   # freeze first
    staff("researcher", "POST", "/admin/klass/policies", {"lower": .7, "upper": .2}, 422)
    staff("researcher", "POST", "/admin/klass/policies", {"lower": .3, "upper": .6, "bkt": {"slip": .5}}, 422)


def test_study1(klass, staff):
    wrong_answers(klass, 3)                                                  # the repeated pattern counts once
    assert staff("researcher", "POST", "/admin/study1/collect", {"n": 100, "seed": 1})["items"] == 3
    assert staff("researcher", "POST", "/admin/study1/collect", {"n": 100})["added"] == 0
    for role, labels in (("researcher", ["quantifier_scope"] * 3), ("collaborator", ["quantifier_scope", "quantifier_scope", "unknown"])):
        for label in labels:
            item = staff(role, "GET", "/admin/study1/next")["item"]
            assert set(item) == {"item_id", "prompt", "pattern", "message", "failing"}       # blind
            staff(role, "POST", f"/admin/study1/items/{item['item_id']}/label", {"label": label})
        assert staff(role, "GET", "/admin/study1/next")["item"] is None
    rep = staff("researcher", "GET", "/admin/study1/report")
    assert rep["agreed"] == 2 and len(rep["disputes"]) == 1
    staff("researcher", "POST", f"/admin/study1/items/{rep['disputes'][0]['item_id']}/agreed", {"label": "unknown"})
    rep = staff("researcher", "GET", "/admin/study1/report")
    e = rep["engine"]
    assert (e["n"], e["coverage"], round(e["named_agreement"], 2)) == (3, 1.0, 0.67)
    assert rep["majority"]["label"] == "quantifier_scope" and rep["llm"] is None
    staff("researcher", "POST", "/admin/study1/items/1/agreed", {"label": "nonsense"}, 422)
    staff("researcher", "POST", "/admin/study1/llm-labels")
    assert staff("researcher", "GET", "/admin/study1/report")["llm"]


def test_study2_is_blind_and_paired(klass, staff):
    wrong_answers(klass, 2, "BC")                                            # recorded without diagnosis
    out = staff("researcher", "POST", "/admin/study2/pairs", {"n": 100, "seed": 2})
    assert out["added"] == 4
    replies = {r.reply_id: r for r in klass.rows(PolicyReply)}
    assert {r.condition for r in replies.values()} == {"diagnosis", "struggle"} and len(replies) == 8
    assert {r.action for r in replies.values() if r.condition == "struggle"} == {"guiding_question", "general_explanation"}
    seen = []
    for _ in range(8):
        item = staff("collaborator", "GET", "/admin/study2/next")["item"]
        assert set(item) == {"reply_id", "prompt", "reference", "context", "pattern", "message", "reply"}
        r = replies[item["reply_id"]]
        seen.append(r.condition)
        staff("collaborator", "POST", f"/admin/study2/replies/{r.reply_id}/rating",
              {"rating": "appropriate" if r.condition == "diagnosis" else "partly_appropriate"})
    assert seen not in (["diagnosis", "struggle"] * 4, ["struggle", "diagnosis"] * 4)
    rep = staff("researcher", "GET", "/admin/study2/report")
    assert (rep["pairs_rated"], rep["diagnosis_better"], rep["weighted_kappa"]) == (4, 4, None)
    assert klass.rows(Decision)                                              # the records are untouched


def test_export(klass, staff):
    who, _ = wrong_answers(klass, 1)
    with klass.factory() as db:
        db.add(Problem(key="=1+1", kind="tutor", topic="t", prompt="p", answer_key={}))
        db.commit()
    z = zipfile.ZipFile(io.BytesIO(staff("researcher", "GET", "/admin/export")))
    assert {"diagnoses.csv", "misconception_state.csv", "skill_state.csv", "learner_events.csv", "skill_scores.csv"} <= set(z.namelist())
    assert "users.csv" not in z.namelist() and "alembic_version.csv" not in z.namelist()
    rows = list(csv.DictReader(io.StringIO(z.read("skill_scores.csv").decode())))
    assert [(r["skill"], r["condition"], r["items"]) for r in rows] == [
        ("classes", "diagnosis", "2"), ("quantifiers", "struggle", "2"), ("anchors", "struggle", "2"), ("groups", "diagnosis", "2")]
    assert rows[0]["delayed"] == ""                                          # missing, not zero
    assert "'=1+1" in z.read("problems.csv").decode()
    everything = b"".join(z.read(n) for n in z.namelist())
    assert b"example.test" not in everything and b"$2b$" not in everything


def test_overview(klass, staff):
    wrong_answers(klass, 1)
    klass.join("CLASS1")
    o = staff("researcher", "GET", "/admin/klass/overview")
    assert (o["study_learners"], o["open_learners"], o["stages"]) == (1, 1, {"session": 1})
    assert o["diagnoses"]["total"] == 2 and o["diagnoses"]["slowest_ms"] < 1000 and o["replies"]["ok"] == 2


def test_login_lock(klass, staff, client):
    body = {"email": "lecturer@example.test", "password": "no"}
    assert [client.post("/auth/login", json=body).status_code for _ in range(6)] == [401] * 5 + [429]
    assert client.post("/auth/login", json={**body, "password": "pw"}).status_code == 429


def test_llm_failure_in_pairs_uses_the_general_text(klass, monkeypatch):
    wrong_answers(klass, 1)

    async def down(*a, **k):
        raise research.llm.LLMError("down")
    monkeypatch.setattr(research.llm, "complete", down)
    with klass.factory() as db:
        asyncio.run(research.make_pairs(db, 5))
    assert {r.status for r in klass.rows(PolicyReply)} == {"fallback"}


def test_decision_times_carry_a_time_zone(klass, staff):
    """Without it a browser reads the UTC time as local time."""
    from datetime import datetime
    wrong_answers(klass, 1)
    item = staff("researcher", "GET", "/admin/decisions")["items"][0]
    assert datetime.fromisoformat(item["at"]).tzinfo is not None
    assert datetime.fromisoformat(staff("researcher", "GET", f"/admin/decisions/{item['decision_id']}/trace")["session"]["at"]).tzinfo is not None
