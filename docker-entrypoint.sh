#!/usr/bin/env bash
set -e

# Wait for Postgres when the web service is wired to the db service.
# (Skipped automatically when POSTGRES_HOST is unset, e.g. SQLite.)
if [ -n "$POSTGRES_HOST" ]; then
  echo "Waiting for Postgres at ${POSTGRES_HOST}:${POSTGRES_PORT:-5432}..."
  until python -c "import socket,sys; s=socket.socket(); s.settimeout(2); sys.exit(s.connect_ex(('${POSTGRES_HOST}', int('${POSTGRES_PORT:-5432}'))))"; do
    sleep 1
  done
  echo "Postgres is up."
fi

# Apply migrations (idempotent — safe to run on every start).
python manage.py migrate --noinput

# Hand off to the container CMD (runserver by default).
exec "$@"
