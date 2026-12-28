# Yelkadosh Market — Lightweight Native Deployment (No Docker)

Run the entire stack directly on a low-RAM Linux server (1–2 GB RAM) or local dev machine without Docker.

## 1. Local Development (No Docker)

### Backend (SQLite + Django)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_yelkadosh
python manage.py runserver 0.0.0.0:8000
```

### Frontend (Vite)
```bash
cd frontend
npm ci
npm run dev
```

### Telegram Bot (`aiogram 3`)
```bash
cd bot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

## 2. Production Native Linux (`systemd` + `gunicorn` + Nginx)

Install system packages: `python3.12-venv`, `postgresql`, `redis-server`, `nginx`, `nodejs` (build step only).

Build frontend static bundle:
```bash
cd /srv/yelkadosh_market/frontend
npm ci && npm run build
# Serve /srv/yelkadosh_market/frontend/dist directly from Nginx
```

Prepare Django backend:
```bash
cd /srv/yelkadosh_market/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
DJANGO_SETTINGS_MODULE=config.settings.prod .venv/bin/python manage.py migrate --noinput
DJANGO_SETTINGS_MODULE=config.settings.prod .venv/bin/python manage.py collectstatic --noinput
DJANGO_SETTINGS_MODULE=config.settings.prod .venv/bin/python manage.py seed_yelkadosh
```

### Sample `systemd` Units

`/etc/systemd/system/yelkadosh-backend.service`:
```ini
[Unit]
Description=Yelkadosh Market Gunicorn Backend
After=network.target postgresql.service redis-server.service

[Service]
User=www-data
WorkingDirectory=/srv/yelkadosh_market/backend
EnvironmentFile=/srv/yelkadosh_market/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/yelkadosh_market/backend/.venv/bin/gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 2 --timeout 60
Restart=always

[Install]
WantedBy=multi-user.target
```

`/etc/systemd/system/yelkadosh-celery.service`:
```ini
[Unit]
Description=Yelkadosh Market Celery Worker
After=network.target redis-server.service

[Service]
User=www-data
WorkingDirectory=/srv/yelkadosh_market/backend
EnvironmentFile=/srv/yelkadosh_market/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/yelkadosh_market/backend/.venv/bin/celery -A config worker -l info --concurrency=1
Restart=always

[Install]
WantedBy=multi-user.target
```

`/etc/systemd/system/yelkadosh-beat.service`:
```ini
[Unit]
Description=Yelkadosh Market Celery Beat
After=network.target redis-server.service

[Service]
User=www-data
WorkingDirectory=/srv/yelkadosh_market/backend
EnvironmentFile=/srv/yelkadosh_market/.env
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/yelkadosh_market/backend/.venv/bin/celery -A config beat -l info
Restart=always

[Install]
WantedBy=multi-user.target
```

`/etc/systemd/system/yelkadosh-bot.service`:
```ini
[Unit]
Description=Yelkadosh Market Telegram Bot
After=network.target yelkadosh-backend.service

[Service]
User=www-data
WorkingDirectory=/srv/yelkadosh_market/bot
EnvironmentFile=/srv/yelkadosh_market/.env
ExecStart=/srv/yelkadosh_market/bot/.venv/bin/python -m app.main
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable & start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now yelkadosh-backend yelkadosh-celery yelkadosh-beat yelkadosh-bot
curl -fsS http://127.0.0.1:8000/api/v1/health/
curl -fsS http://127.0.0.1:8081/health
```

## 3. Production Ops Hooks

### SMS adapters (disabled by default)
SMS delivery is provider-agnostic (`backend/apps/notifications/sms.py`) and strictly gated:
- `SMS_ENABLED=false` (default) — `send_sms()` is a no-op, no network calls ever.
- `SMS_PROVIDER=console` — log-only adapter for dev/staging.
- `SMS_PROVIDER=eskiz` — Eskiz.uz adapter stub; requires `ESKIZ_EMAIL` and `ESKIZ_PASSWORD`.
  Without credentials it skips; the live HTTP integration is intentionally not wired yet.

### Optional Sentry error tracking
Set a non-empty `SENTRY_DSN` in `.env` to enable. The init in `config/settings/prod.py` is
safe when `sentry-sdk` is not installed (silently skipped). To actually report errors:
```bash
/srv/yelkadosh_market/backend/.venv/bin/pip install sentry-sdk
```
Tune with `SENTRY_ENVIRONMENT` (default `production`) and `SENTRY_TRACES_SAMPLE_RATE` (default `0.0`).
`send_default_pii=False` — no customer phone numbers or payloads are sent.

### Database backups + Telegram offsite upload
`scripts/db_backup_restore.sh backup --upload-telegram` dumps PostgreSQL, verifies gzip
integrity, then sends the archive to a Telegram chat via the Bot API (`sendDocument`, ≤50 MB).
Requires `BACKUP_TELEGRAM_BOT_TOKEN` and `BACKUP_TELEGRAM_CHAT_ID` in the environment;
missing credentials or a failed upload exit non-zero so cron alerting catches it.
```bash
# Compose-based hosts:
BACKUP_TELEGRAM_BOT_TOKEN=... BACKUP_TELEGRAM_CHAT_ID=... \
  ./scripts/db_backup_restore.sh backup --upload-telegram
```
On native (no-Docker) hosts the dump step is a plain `pg_dump`:
```bash
pg_dump -U yelkadosh -d yelkadosh --no-owner --no-acl | gzip -9 \
  > backups/yelkadosh_$(date +%Y%m%d_%H%M%S).sql.gz
```
Restore dry-runs (`dry-run-restore <file.sql.gz>`) always use a temporary database and
never touch production data.

## 4. Minimal RAM Budget Estimate
- PostgreSQL 16 (tuned `shared_buffers=128MB`): ~180 MB
- Redis 7 (`maxmemory 64mb`): ~25 MB
- Gunicorn (2 workers): ~140 MB
- Celery Worker (concurrency 1) + Beat: ~130 MB
- `aiogram 3` Bot: ~55 MB
- Nginx static frontend: ~15 MB
- **Total:** ~545 MB (comfortably runs on a 1 GB VPS without Docker overhead).
