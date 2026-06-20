# Deployment Guide — Hetzner VPS

Target: Hetzner CX21 (2 vCPU, 4 GB RAM) running Ubuntu 24.04 LTS.

---

## 1. Provision the Server

```bash
apt update && apt upgrade -y
apt install -y python3.12 python3.12-venv python3.12-dev \
               postgresql postgresql-contrib \
               nginx \
               git \
               build-essential
```

---

## 2. Create the PostgreSQL Database

```bash
sudo -u postgres psql
```

```sql
CREATE USER chatbots_prod WITH PASSWORD '<strong-password>';
CREATE DATABASE chatbots_prod OWNER chatbots_prod;
\q
```

---

## 3. Deploy the Application

```bash
# As root or a deploy user
git clone <your-repo-url> /var/www/chatbots
cd /var/www/chatbots

python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 4. Configure Environment Variables

```bash
cp .env.example .env
nano .env
```

Production `.env`:

```
SECRET_KEY=<generate: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())">
DEBUG=False
DATABASE_URL=postgres://chatbots_prod:<password>@localhost:5432/chatbots_prod
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com
BOT_ENGINE=embeddings
EMBEDDING_THRESHOLD=0.45
```

> **Low-RAM hosts (< 2 GB):** Set `BOT_ENGINE=tfidf`. The TF-IDF mode uses negligible memory and requires no model download.

---

## 5. Pre-Download the Embedding Model (embeddings mode only)

Run this once before starting the service. It downloads the model (~80 MB) and caches it locally so first requests don't time out:

```bash
HF_HOME=/var/www/chatbots/.hf_cache \
  .venv/bin/python -c \
  "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2'); print('Done.')"
```

Add `HF_HOME=/var/www/chatbots/.hf_cache` to `.env` so Gunicorn workers find the cached model:

```
HF_HOME=/var/www/chatbots/.hf_cache
```

**RAM note:** The `all-MiniLM-L6-v2` model uses ~90 MB per Gunicorn worker. With 2 workers (recommended for CX21) that is ~180 MB for model weights, plus Django/Python overhead (~150 MB per worker). Total: ~650 MB, well within 4 GB.

---

## 6. Collect Static Files and Run Migrations

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod \
  .venv/bin/python manage.py collectstatic --noinput

DJANGO_SETTINGS_MODULE=config.settings.prod \
  .venv/bin/python manage.py migrate

DJANGO_SETTINGS_MODULE=config.settings.prod \
  .venv/bin/python manage.py createsuperuser
```

---

## 7. Systemd Service (Gunicorn)

Create `/etc/systemd/system/chatbots.service`:

```ini
[Unit]
Description=ChatBot Platform — Gunicorn
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/chatbots
EnvironmentFile=/var/www/chatbots/.env
Environment="DJANGO_SETTINGS_MODULE=config.settings.prod"
ExecStart=/var/www/chatbots/.venv/bin/gunicorn \
    --workers 2 \
    --bind unix:/run/chatbots.sock \
    --access-logfile /var/log/chatbots/access.log \
    --error-logfile /var/log/chatbots/error.log \
    --timeout 120 \
    config.wsgi:application
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
mkdir -p /var/log/chatbots
chown www-data:www-data /var/log/chatbots

chown -R www-data:www-data /var/www/chatbots

systemctl daemon-reload
systemctl enable chatbots
systemctl start chatbots
systemctl status chatbots
```

**Worker count:** 2 workers is appropriate for CX21 with `embeddings` mode. If you switch to `tfidf` mode you can safely run 4+ workers.

---

## 8. Nginx Configuration

Create `/etc/nginx/sites-available/chatbots`:

```nginx
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com www.yourdomain.com;

    ssl_certificate     /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;

    client_max_body_size 4M;

    location /static/ {
        alias /var/www/chatbots/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    location / {
        proxy_pass http://unix:/run/chatbots.sock;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120;
    }
}
```

```bash
ln -s /etc/nginx/sites-available/chatbots /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx
```

---

## 9. SSL Certificate (Let's Encrypt)

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

Certbot auto-renews via a systemd timer. Verify: `systemctl status certbot.timer`.

---

## 10. Firewall

```bash
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw enable
```

---

## 11. Deployment Checklist

Before going live, verify:

- [ ] `DEBUG=False` in `.env`
- [ ] `SECRET_KEY` is a long random string (not the dev placeholder)
- [ ] `ALLOWED_HOSTS` contains only your domain(s)
- [ ] `python manage.py check --deploy --settings=config.settings.prod` shows 0 errors
- [ ] `collectstatic` completed without errors
- [ ] All migrations applied
- [ ] Gunicorn service is running (`systemctl status chatbots`)
- [ ] Nginx returns 200 for `https://yourdomain.com/accounts/login/`
- [ ] `https://yourdomain.com/b/<slug>/` 404s for inactive bots, loads for active ones

---

## 12. Updating the Application

```bash
cd /var/www/chatbots
git pull
source .venv/bin/activate
pip install -r requirements.txt
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py migrate
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py collectstatic --noinput
systemctl restart chatbots
```

---

## 13. Optional: Re-embed Knowledge Entries After Engine Change

If you switch `BOT_ENGINE` from `tfidf` to `embeddings`, existing entries lack stored vectors. Run:

```bash
DJANGO_SETTINGS_MODULE=config.settings.prod .venv/bin/python manage.py embed_all
```

This command iterates all `KnowledgeEntry` rows without embeddings and computes them. It can be run while the server is live — new queries will fall back gracefully until their entries are embedded.
