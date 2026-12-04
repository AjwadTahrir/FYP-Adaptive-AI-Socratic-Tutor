import dataclasses
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app import main
from app.config import check_production_settings, settings
from app.models import PolicyVersion, User
from app.seed import seed_all

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def accounts(monkeypatch):
    monkeypatch.setattr(settings, "researcher_email", "Res@Example.test")
    monkeypatch.setattr(settings, "researcher_password", "research-pw")
    monkeypatch.setattr(settings, "collaborator_email", "col@example.test")
    monkeypatch.setattr(settings, "collaborator_password", "collab-pw")


def test_seed_all_is_idempotent(factory, accounts, monkeypatch):
    with factory() as db:                       # factory already loaded the content
        out = seed_all(db)
        assert out == {"content_added": 0, "policy_created": True, "users": ["created researcher", "created collaborator"]}
        pv = db.scalars(select(PolicyVersion)).one()
        assert pv.frozen and pv.active and pv.weights == {"e": 0.3, "h": 0.3, "t": 0.3, "c": 0.1}
        assert (pv.lower_threshold, pv.upper_threshold) == (0.3, 0.6)
        assert seed_all(db) == {"content_added": 0, "policy_created": False, "users": []}
        monkeypatch.setattr(settings, "collaborator_password", "new-pw")
        assert seed_all(db)["users"] == ["updated collaborator"]
        assert {u.email for u in db.scalars(select(User))} == {"res@example.test", "col@example.test"}


def test_seeded_logins_work_and_policy_is_logged(client, factory, accounts):
    with factory() as db:
        seed_all(db)
    r = client.post("/auth/login", json={"email": "res@example.test", "password": "research-pw"})
    assert r.status_code == 200 and r.json()["role"] == "researcher"
    assert client.post("/auth/login", json={"email": "col@example.test", "password": "collab-pw"}).json()["role"] == "collaborator"

    from tests.test_api_admin import session_with_turns
    session_with_turns(client, factory)
    from app.models import Decision
    with factory() as db:
        assert {d.policy_version_id for d in db.scalars(select(Decision))} == {1}


def test_production_checks():
    local = dataclasses.replace(settings, database_url="sqlite:///x.db", jwt_secret="short")
    assert check_production_settings(local) == ([], [])
    prod = dataclasses.replace(settings, database_url="postgresql://u@h/db", jwt_secret="short", llm_provider="mock")
    errors, warnings = check_production_settings(prod)
    assert "JWT_SECRET" in errors[0] and "mock" in warnings[0]
    ok = dataclasses.replace(prod, jwt_secret="x" * 40, llm_provider="anthropic", llm_api_key="k")
    assert check_production_settings(ok) == ([], [])
    assert "LLM_API_KEY" in check_production_settings(dataclasses.replace(ok, llm_api_key=""))[1][0]


def test_startup_refuses_weak_secret(monkeypatch):
    monkeypatch.setattr(settings, "database_url", "postgresql://u@h/db")
    monkeypatch.setattr(settings, "jwt_secret", "change-me")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        main.startup()


def _env_settings(**env) -> str:
    code = "from app.config import settings as s; print(s.llm_temperature, s.llm_effort, s.llm_max_tokens)"
    full = {**{k: v for k, v in os.environ.items() if not k.startswith("LLM_")}, "TUTOR_NO_DOTENV": "1", **env}
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=full, capture_output=True,
                          text=True, check=True).stdout.strip()


def test_provider_defaults():
    assert _env_settings(LLM_PROVIDER="anthropic") == "None low 1024"      # current Claude models reject temperature
    assert _env_settings(LLM_PROVIDER="openai") == "0.2 None 1024"
    assert _env_settings(LLM_PROVIDER="anthropic", LLM_TEMPERATURE="0.5", LLM_EFFORT="") == "0.5 None 1024"


def test_update_tests_only_on_request(factory):
    from app import content
    from app.models import Problem
    from app.seed import update_tests
    from sqlalchemy import select
    with factory() as db:
        seed_all(db)
        p01 = db.scalars(select(Problem).where(Problem.key == "P01")).one()
        p01.answer_key = {"tests": p01.answer_key["tests"][:5]}     # an older database
        db.commit()
        assert seed_all(db)["content_added"] == 0
        assert len(db.get(Problem, p01.problem_id).answer_key["tests"]) == 5    # start-up leaves it alone
        assert update_tests(db) == ["P01"]
        assert db.get(Problem, p01.problem_id).answer_key["tests"] == content.TUTOR_PROBLEMS[0]["tests"]
        assert update_tests(db) == []
