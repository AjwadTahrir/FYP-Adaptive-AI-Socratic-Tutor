from __future__ import annotations

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


def _url(u: str) -> str:
    # Neon/Render give postgres:// or postgresql:// URLs; use the psycopg 3 driver.
    if u.startswith("postgres://"):
        u = "postgresql://" + u[len("postgres://"):]
    if u.startswith("postgresql://"):
        u = "postgresql+psycopg://" + u[len("postgresql://"):]
    return u


URL = _url(settings.database_url)
engine = create_engine(URL, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})

if URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):  # enforce foreign keys in SQLite too
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def add_missing_columns(eng) -> list[str]:
    """create_all does not add columns to a table that already exists. Add the ones introduced
    after the first release, keeping every row. Safe to run on every start. Returns what was added."""
    added = []
    for table, column in (("participants", "lesson_completed_at"),):
        if column in {c["name"] for c in inspect(eng).get_columns(table)}:
            continue
        col_type = Base.metadata.tables[table].c[column].type.compile(eng.dialect)
        # PostgreSQL: another process may add it between the check and the ALTER. SQLite has no IF NOT EXISTS here.
        guard = "IF NOT EXISTS " if eng.dialect.name == "postgresql" else ""
        with eng.begin() as conn:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {guard}{column} {col_type}"))
        added.append(f"{table}.{column}")
    return added


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
