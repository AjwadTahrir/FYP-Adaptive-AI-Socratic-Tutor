"""Alembic environment. The app passes its own connection (app/migrate.py); the command line uses DATABASE_URL."""
from alembic import context

from app import models  # noqa: F401  (registers the tables)
from app.db import Base


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


conn = context.config.attributes.get("connection")
if conn is not None:
    run(conn)
else:
    from app.db import engine
    with engine.connect() as c:
        run(c)
        c.commit()
