# syntax=docker/dockerfile:1

FROM python:3.12-slim

# - no .pyc files (keeps the bind-mounted source clean & avoids perm issues)
# - unbuffered stdout/stderr so logs stream straight to `docker compose logs`
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings.dev

WORKDIR /app

# System packages: build toolchain for any sdist-only wheels, libpq for psycopg2.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first so this layer is cached unless requirements change.
# requirements-dev.txt pulls in requirements.txt plus pytest/factory-boy, so the
# same image can run the app and the test suite.
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt

# Application code (overlaid by a bind mount in docker-compose for live reload).
COPY . .

# Run as an unprivileged user.
RUN useradd --create-home appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Entrypoint waits for the DB (if any) and applies migrations before the CMD.
# Invoked via bash so it works even when the bind mount drops the +x bit.
ENTRYPOINT ["bash", "/app/docker-entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
