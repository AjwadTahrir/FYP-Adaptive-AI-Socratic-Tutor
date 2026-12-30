import os

os.environ["TUTOR_NO_DOTENV"] = "1"          # never load a developer's backend/.env into tests

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (registers the tables)
from app.api import auth_routes
from app.config import settings
from app.db import Base, get_db
from app.models import Participant
from app.seed import seed_content


@pytest.fixture(autouse=True)
def _settings(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mock")
    monkeypatch.setattr(settings, "llm_model", "mock")
    monkeypatch.setattr(settings, "score_reasoning_with_llm", True)
    monkeypatch.setattr(settings, "session_minutes", 25)
    monkeypatch.setattr(settings, "study_design", "three_condition")   # Klass tests use the klass fixture
    auth_routes._failed.clear()
    monkeypatch.setattr(settings, "checkin_every", 3)
    monkeypatch.setattr(settings, "delayed_days", 7)
    monkeypatch.setattr(settings, "pretest_cut", 4)
    monkeypatch.setattr(settings, "study_code", "REGEX2027")
    monkeypatch.setattr(settings, "jwt_secret", "test-secret-that-is-at-least-32-bytes-long")


@pytest.fixture
def factory():
    """In-memory SQLite shared by the test and the app (StaticPool = one connection)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    make = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with make() as s:
        seed_content(s)
    yield make
    engine.dispose()


@pytest.fixture
def db(factory):
    s = factory()
    yield s
    s.close()


@pytest.fixture
def client(factory):
    from app.main import app

    def _db():
        s = factory()
        try:
            yield s
        finally:
            s.close()
    app.dependency_overrides[get_db] = _db
    yield TestClient(app)          # not used as a context manager: no startup create_all on the real DB
    app.dependency_overrides.clear()


@pytest.fixture
def make_participant(db):
    def make(condition="adaptive", webcam=False, code="P0001"):
        p = Participant(participant_id=code, seq=int(code[1:]), condition=condition, form_order="ABC", year_of_study=2,
                        prior_experience="some", learning_preference="examples", webcam_consent=webcam)
        db.add(p)
        db.commit()
        return p
    return make


@pytest.fixture
def klass(client, factory, monkeypatch):
    """The revised design with its own content, and helpers to move a synthetic learner through it."""
    from app.seed import seed_klass
    from tests.klass_helpers import Klass
    monkeypatch.setattr(settings, "study_design", "klass")
    monkeypatch.setattr(settings, "class_code", "CLASS1")
    with factory() as s:
        seed_klass(s)
    return Klass(client, factory)
