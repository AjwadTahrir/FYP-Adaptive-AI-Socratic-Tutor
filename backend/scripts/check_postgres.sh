#!/usr/bin/env bash
# Run the migrations and the Klass scenario on a throwaway PostgreSQL container. Needs Docker. Run from backend/.
set -euo pipefail
name=klass-pg-check-$$
docker run -d --rm --name "$name" -e POSTGRES_PASSWORD=x -p 127.0.0.1:55439:5432 postgres:17-alpine >/dev/null
trap 'docker stop "$name" >/dev/null' EXIT
for _ in $(seq 40); do docker exec "$name" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && break; sleep 1; done
export TUTOR_NO_DOTENV=1 KLASS_PG_URL="postgresql+psycopg://postgres:x@127.0.0.1:55439/postgres"
"${PYTHON:-python}" -m pytest -q --no-header -W ignore tests/test_postgres.py
