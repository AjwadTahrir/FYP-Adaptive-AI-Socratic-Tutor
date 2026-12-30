"""Migrations on throwaway SQLite files. PostgreSQL is covered by scripts/check_postgres.sh."""
import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app import migrate
from app.db import Base


@pytest.fixture
def eng(tmp_path):
    e = create_engine(f"sqlite:///{(tmp_path / 'x.db').as_posix()}")
    yield e
    e.dispose()


def baseline(eng):
    with eng.begin() as c:
        command.upgrade(migrate.config(c), "0001")
        c.execute(text("INSERT INTO participants (participant_id, seq, form_order, condition, webcam_consent, consented_at) "
                       "VALUES ('OLD1', 1, 'ABC', 'adaptive', 1, '2026-11-01')"))


def test_new_database_matches_the_models(eng):
    assert migrate.upgrade(eng) == migrate.upgrade(eng)
    with eng.connect() as c:
        assert compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata) == []


def test_old_database_without_a_version_keeps_its_rows(eng, tmp_path):
    baseline(eng)
    with eng.begin() as c:                              # as create_all left it: no version, no newest column
        c.execute(text("DROP TABLE alembic_version"))
        c.execute(text("ALTER TABLE participants DROP COLUMN lesson_completed_at"))
    migrate.upgrade(eng)
    with eng.connect() as c:
        row = c.execute(text("SELECT * FROM participants")).mappings().one()
    assert (row["participant_id"], row["condition"], row["design"], row["mode"]) == ("OLD1", "adaptive", "three_condition", "study")
    assert (tmp_path / "x.db.before-0001.bak").exists()


def test_downgrade_keeps_the_old_tables(eng):
    baseline(eng)
    migrate.upgrade(eng)
    with eng.begin() as c:
        command.downgrade(migrate.config(c), "0001")
    assert "diagnoses" not in inspect(eng).get_table_names()
    with eng.connect() as c:
        assert c.execute(text("SELECT count(*) FROM participants")).scalar() == 1
