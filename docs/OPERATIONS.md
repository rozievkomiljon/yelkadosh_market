# Yelkadosh Market — Operations, Healthchecks & Release Checklist

This guide covers **only** the `yelkadosh_market` stack (`postgres`, `redis`, `backend`, `celery-worker`, `celery-beat`, `bot`, `frontend`). Do not modify unrelated host services or edge proxies.

## 1. Required Manual Secrets (`.env`)

Copy `.env.example` to `.env` (never commit `.env`) and populate:

| Variable | Description |
| :--- | :--- |
| `DJANGO_SECRET_KEY` | Strong 50+ char random string (`python -c "import secrets; print(secrets.token_urlsafe(50))"`) |
| `POSTGRES_PASSWORD` | Strong database password (matching `DATABASE_URL`) |
| `INTERNAL_SERVICE_KEY` | Shared constant-time secret between Django and `aiogram 3` bot |
| `BOT_TOKEN` | Token from `@BotFather` |
| `BOT_USERNAME` | Bot handle without `@` (e.g., `yelkadosh_market_bot`) |
| `STAFF_GROUP_CHAT_ID` | Negative integer chat ID of the staff picking Telegram group |
| `OWNER_TELEGRAM_IDS` | Comma-separated owner Telegram user IDs |
| `WEBHOOK_BASE_URL` | HTTPS base URL when `BOT_MODE=webhook` (leave empty for `polling`) |
| `WEBHOOK_SECRET` | Secret token verified on `/tg/webhook` |
| `SITE_URL` / `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` | Public origin URLs |

## 2. Service Healthchecks

| Service | Check Command / Endpoint | Expected |
| :--- | :--- | :--- |
| `postgres` | `docker compose exec postgres pg_isready -U yelkadosh -d yelkadosh` | `accepting connections` |
| `redis` | `docker compose exec redis redis-cli ping` | `PONG` |
| `backend` | `curl -fsS http://127.0.0.1:8000/api/v1/health/` | `{"status":"ok","db":"ok","redis":"ok"}` |
| `celery-worker` | `docker compose exec celery-worker celery -A config inspect ping` | `pong` |
| `celery-beat` | `docker compose logs --tail=30 celery-beat` | Scheduler active (`Asia/Tashkent`) |
| `bot` | `curl -fsS http://127.0.0.1:8081/health` | `{"status":"ok"}` |
| `frontend` | `curl -I http://127.0.0.1/` | `HTTP/1.1 200 OK` |

## 3. Safe Zero-Downtime Rollout (Service-Level)

Never run `docker compose down -v` or `docker system prune -a --volumes`.

```bash
# 1. Backup database before schema changes
./scripts/db_backup_restore.sh backup

# 2. Rebuild only changed services
docker compose up -d --build backend
docker compose up -d --build celery-worker celery-beat
docker compose up -d --build bot
docker compose up -d --build frontend

# 3. Verify health and logs
docker compose ps
docker compose logs --tail=50 backend bot frontend
curl -fsS http://127.0.0.1/api/v1/health/
curl -I http://127.0.0.1/
```

## 4. Database Backup & Non-Destructive Restore Dry-Run

```bash
# Create compressed pg_dump backup in ./backups/
./scripts/db_backup_restore.sh backup

# Verify archive restores cleanly into a temporary DB (dropped on exit)
./scripts/db_backup_restore.sh dry-run-restore ./backups/yelkadosh_YYYYMMDD_HHMMSS.sql.gz
```

## 5. CI Pipeline

GitHub Actions (`.github/workflows/ci.yml`) runs on pushes/PRs to `main` and `feat/**`:
- **Backend**: PostgreSQL 16 + Redis 7 services, `manage.py check`, `makemigrations --check --dry-run`, `migrate`, double `seed_yelkadosh` idempotency check, full `pytest` (including real PostgreSQL `select_for_update()` concurrency tests).
- **Frontend**: `npm ci`, `npx tsc --noEmit`, `npm test` (Vitest), `npm run build`.
- **Bot**: `python -m compileall`, `pytest`.

## 6. Post-Launch Operator Verification

1. Place a test Click & Collect order using promo `YELKA10` on the storefront.
2. Confirm picking card arrives in `STAFF_GROUP_CHAT_ID` and matches `/admin` Kanban (`received`).
3. Tap `Yig'ishni boshlash` → `Tayyor deb belgilash` → `Topshirildi` (verify customer Telegram alert & `3%` cashback credit).
4. Apply a `-25%` quick discount in `/admin` Owner Dashboard with a mandatory reason and confirm `AuditLog` shows `old_value → new_value`.
5. Run `/today`, `/shift`, `/nasiya`, and `/profit` as owner in Telegram and confirm live KPI parity with `/admin`.
6. Configure Owner POS override PIN via `POST /api/v1/owner/pos-pin/` before opening live cashier shifts.
7. Set `CLICK_*` / `PAYME_*` merchant secrets (keep `PAYMENT_SANDBOX=false` in production) and register webhook URLs:
   - Click: `https://<domain>/api/v1/payments/click/webhook/`
   - Payme: `https://<domain>/api/v1/payments/payme/webhook/`
8. Celery Beat schedule (`Asia/Tashkent`): `08:00` expiring & low-stock scanners, `09:00` nasiya due/overdue reminders, `23:05` nightly P&L digest.
9. Thermal printing from `/pos`: choose `58mm` or `80mm` width in the receipt modal and disable browser headers/footers in print dialog.
10. AI Sales Mode (optional): set `AI_BOT_ENABLED=true` and `LLM_API_KEY`; leave disabled or empty for deterministic catalog keyword search.
