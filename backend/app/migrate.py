"""Bring the database to the current schema (Alembic). Runs on every start and is safe to repeat.

    python -m app.migrate        (from backend/; uses DATABASE_URL)

A database made before migrations existed has tables but no version: it is marked as the baseline first.
An SQLite file is copied next to itself before its schema changes; for PostgreSQL take a branch or dump."""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from app.db import add_missing_columns

log = logging.getLogger("tutor")
ROOT = Path(__file__).resolve().parents[1]
BASELINE = "0001"


def config(conn=None) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["connection"] = conn
    return cfg


def backup_sqlite(eng, revision: str | None) -> Path | None:
    path = eng.url.database
    if eng.dialect.name != "sqlite" or not path or path == ":memory:" or not Path(path).exists():
        return None
    target = Path(f"{path}.before-{revision or 'empty'}.bak")
    if not target.exists():
        src, dst = sqlite3.connect(path), sqlite3.connect(target)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
    return target


def upgrade(eng) -> str:
    """Returns the revision the database is at afterwards."""
    head = ScriptDirectory.from_config(config()).get_current_head()
    with eng.connect() as conn:
        current = MigrationContext.configure(conn).get_current_revision()
        has_tables = inspect(conn).has_table("participants")
    if current == head:
        return head
    if has_tables:
        log.info("database backup: %s", backup_sqlite(eng, current or BASELINE))
        if current is None:
            add_missing_columns(eng)                     # the last change made before migrations existed
    with eng.begin() as conn:
        if eng.dialect.name == "postgresql":             # two workers starting together
            conn.execute(text("SELECT pg_advisory_xact_lock(727001)"))
        if has_tables and current is None:
            command.stamp(config(conn), BASELINE)
        command.upgrade(config(conn), "head")
    return head


if __name__ == "__main__":  # pragma: no cover
    from app.db import engine
    print(upgrade(engine))
