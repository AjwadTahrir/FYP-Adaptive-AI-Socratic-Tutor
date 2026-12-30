"""The same schema and flow on PostgreSQL. Skipped unless scripts/check_postgres.sh provides a database."""
import os

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app import migrate
from app.config import settings
from app.db import Base, get_db
from app.seed import seed_all, seed_klass
from tests.klass_helpers import Klass

URL = os.getenv("KLASS_PG_URL")
pytestmark = pytest.mark.skipif(not URL, reason="run scripts/check_postgres.sh")


def test_migrate_and_play(monkeypatch):
    from app.main import app
    eng = create_engine(URL)
    with eng.begin() as c:
        command.upgrade(migrate.config(c), "0001")
        c.execute(text("INSERT INTO participants (participant_id, seq, form_order, webcam_consent, consented_at) "
                       "VALUES ('OLD1', 1, 'ABC', false, now())"))
        c.execute(text("DROP TABLE alembic_version"))
    migrate.upgrade(eng)
    with eng.connect() as c:
        assert compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata) == []
        assert c.execute(text("SELECT design FROM participants")).scalar() == "three_condition"
    make = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(settings, "study_design", "klass")
    with make() as db:
        seed_all(db), seed_klass(db)

    def _db():
        with make() as s:
            yield s
    app.dependency_overrides[get_db] = _db
    try:
        kl = Klass(TestClient(app), make)
        who = kl.to_practice("AD")
        sid = kl.skip_to(who, "groups")["session_id"]
        kl.turn(who, sid, kind="attempt", pattern="^ha{2,}$")
        assert kl.turn(who, sid, kind="attempt", pattern="^(ha){2,}$")["phase"] == "check"
        assert kl.post(who, f"/sessions/{sid}/check", {"pattern": "^(no){2,}$"})["feedback"]["correct"]
        assert kl.c.delete(f"/participants/{who}", headers=kl.h(who)).status_code == 200
        with make() as db:
            from app.services import research, staff
            research.overview(db), staff.class_view(db), staff.decision_list(db, search="a")
    finally:
        app.dependency_overrides.clear()
        eng.dispose()
