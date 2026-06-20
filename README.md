# ChatBot Platform

A multi-tenant SaaS where any business can create a hosted chatbot powered by their own knowledge base. No paid AI API costs — all inference is local.

## Stack

- Python 3.12, Django 5.x, Django REST Framework
- PostgreSQL
- sentence-transformers (`all-MiniLM-L6-v2`) or scikit-learn TF-IDF for local inference
- Nginx + Gunicorn (production)

## Local Setup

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
