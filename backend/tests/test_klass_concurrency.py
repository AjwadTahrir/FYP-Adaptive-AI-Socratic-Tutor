"""A slow language model must not hold the database: everyone else has to be able to work meanwhile."""
import sqlite3

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import seed
from app.config import settings
from app.db import Base, get_db
from app.llm import client as llm
from app.main import app
from tests.klass_helpers import Klass


def test_other_learners_can_write_while_the_model_answers(tmp_path, monkeypatch):
    path = tmp_path / "slow.db"
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        seed.seed_content(db)
        seed.seed_klass(db)
    monkeypatch.setattr(settings, "study_design", "klass")

    def override():
        db = factory()
        try:
            yield db
        finally:
            db.close()
    monkeypatch.setitem(app.dependency_overrides, get_db, override)
    real, wrote = llm.complete, []

    async def slow(*args, **kwargs):
        other = sqlite3.connect(path, timeout=0)          # a second learner saves something at this moment
        other.execute("UPDATE participants SET year_of_study = 3")
        other.commit()
        saved = other.execute("SELECT count(*) FROM turns WHERE kind = 'attempt'").fetchone()[0]
        other.close()
        wrote.append(saved)
        return await real(*args, **kwargs)
    monkeypatch.setattr(llm, "complete", slow)

    klass = Klass(TestClient(app), factory)
    who = klass.to_practice()
    sid = klass.post(who, "/sessions", {"skill": "classes"})["session_id"]
    out = klass.turn(who, sid, kind="attempt", pattern="x")
    assert wrote == [1] and out["items"][-1]["role"] == "tutor"
    engine.dispose()
