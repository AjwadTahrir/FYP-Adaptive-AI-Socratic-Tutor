import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import content
from app.config import settings
from app.db import Base
from app import models  # noqa: F401  (registers the tables)
from app.models import Participant, Problem


@pytest.fixture(autouse=True)
def _mock_llm(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "mock")
    monkeypatch.setattr(settings, "llm_model", "mock")
    monkeypatch.setattr(settings, "score_reasoning_with_llm", True)
    monkeypatch.setattr(settings, "session_minutes", 25)
    monkeypatch.setattr(settings, "checkin_every", 3)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    for i, p in enumerate(content.TUTOR_PROBLEMS):
        s.add(Problem(key=p["key"], kind="tutor", topic=p["concept"], title=p["title"], prompt=p["prompt"],
                      answer_key={"tests": p["tests"]}, reference_solution=p["reference"], hints=p["hints"],
                      difficulty=p["difficulty"], sort_order=i + 1))
    s.commit()
    yield s
    s.close()
    engine.dispose()


@pytest.fixture
def make_participant(db):
    def make(condition="adaptive", webcam=False, code="P0001"):
        p = Participant(participant_id=code, seq=1, condition=condition, form_order="ABC", year_of_study=2,
                        prior_experience="some", learning_preference="examples", webcam_consent=webcam)
        db.add(p)
        db.commit()
        return p
    return make
