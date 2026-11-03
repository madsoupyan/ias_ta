#!/bin/sh
set -e

echo "[entrypoint] Waiting for the database..."
python - <<'PY'
import os
import sys
import time

import psycopg2

url = os.environ.get("DATABASE_URL", "")
if not url:
    sys.exit("[entrypoint] DATABASE_URL is not set")

url = url.replace("postgresql+psycopg2://", "postgresql://", 1)

for attempt in range(1, 61):
    try:
        psycopg2.connect(url, connect_timeout=3).close()
        print(f"[entrypoint] Database reachable (attempt {attempt}).")
        break
    except psycopg2.OperationalError:
        time.sleep(2)
else:
    sys.exit("[entrypoint] Database not reachable after 120s; aborting.")
PY

echo "[entrypoint] Applying database migrations..."
flask --app wsgi db upgrade

echo "[entrypoint] Seeding application data..."
flask --app wsgi init-app

echo "[entrypoint] Starting gunicorn..."
exec gunicorn \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-3}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --access-logfile - \
    --error-logfile - \
    wsgi:app
