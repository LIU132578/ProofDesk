#!/usr/bin/env sh
set -eu

if [ "${AUTO_INIT_DEMO:-false}" = "true" ]; then
  echo "[Entrypoint] AUTO_INIT_DEMO=true -> running Alembic migrations and deterministic demo seed..."
  python -m app.scripts.init_demo --seed "${DEMO_SEED:-20261202}"
elif [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "[Entrypoint] RUN_MIGRATIONS=true -> applying Alembic migrations..."
  alembic upgrade head
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
