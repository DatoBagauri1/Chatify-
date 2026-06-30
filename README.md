# ChatBot Platform

A multi-tenant SaaS where any business can create a hosted chatbot powered by their own knowledge base. No paid AI API costs — all inference is local.

## Stack

- Python 3.12, Django 5.x, Django REST Framework
- PostgreSQL
- sentence-transformers (`all-MiniLM-L6-v2`) or scikit-learn TF-IDF for local inference
- Nginx + Gunicorn (production)

## Run with Docker (recommended)

The only prerequisite is Docker Desktop (or Docker Engine + Compose). No local
Python or PostgreSQL install needed.

```bash
docker compose up --build
```

This builds the image, starts PostgreSQL, waits for it, applies migrations, and
serves the app with live code reload at <http://localhost:8000>. The compose
file ships sensible dev defaults (settings, secret key, `DATABASE_URL`,
`BOT_ENGINE=tfidf`), so no `.env` is required to get started.

Common tasks:

```bash
docker compose run --rm web python manage.py createsuperuser
docker compose run --rm web pytest --tb=short -q
docker compose run --rm web python manage.py makemigrations
docker compose down            # stop (add -v to also drop the database volume)
```

Notes:

- App code is bind-mounted, so edits on the host reload automatically.
- The database lives in the `pgdata` named volume and persists across restarts.
- To use the higher-accuracy embeddings engine, set `BOT_ENGINE: embeddings` on
  the `web` service in `docker-compose.yml` (downloads ~80 MB on first request,
  cached in the `hfcache` volume).
- For production, the included `Dockerfile` runs `config.settings.dev` by
  default; override `DJANGO_SETTINGS_MODULE=config.settings.prod` and the CMD to
  Gunicorn — see [docs/deploy.md](docs/deploy.md).

## Local Setup (without Docker)

### 1. Prerequisites

- Python 3.12+
- PostgreSQL running locally

### 2. Install dependencies

```bash
pip install -r requirements-dev.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your values
```

Required env vars:

| Variable | Description |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `True` for dev, `False` for prod |
| `DATABASE_URL` | e.g. `postgres://user:pass@localhost:5432/chatbots_db` |
| `ALLOWED_HOSTS` | Comma-separated, e.g. `localhost,127.0.0.1` |
| `BOT_ENGINE` | `embeddings` (default) or `tfidf` (low-resource) |
| `EMBEDDING_THRESHOLD` | Cosine similarity cutoff, default `0.45` |

### 4. Create PostgreSQL database

```sql
CREATE USER chatbots_user WITH PASSWORD 'chatbots_pass';
CREATE DATABASE chatbots_db OWNER chatbots_user;
```

### 5. Run migrations

```bash
python manage.py migrate
```

### 6. Create superuser

```bash
python manage.py createsuperuser
```

### 7. Run development server

```bash
python manage.py runserver
```

Visit `http://localhost:8000/accounts/register/` to sign up.

## Bot Engine

Set `BOT_ENGINE` in `.env`:

- **`embeddings`** (default): uses `sentence-transformers` model `all-MiniLM-L6-v2`. Requires ~1–2 GB RAM. Downloads the model (~80 MB) on first use.
- **`tfidf`**: uses scikit-learn TF-IDF. Negligible RAM, no model download. Less accurate on paraphrases.

## Running Tests

```bash
pytest --tb=short -v
```

## Public Bot URL

Once a bot is activated, it's accessible at `/b/<slug>/`.

## Deploy

See [docs/deploy.md](docs/deploy.md) for Hetzner VPS deployment instructions.
