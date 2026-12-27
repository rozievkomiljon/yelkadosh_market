# Yelkadosh Market (`@yelkadosh_market_`)

Production-ready MVP for **Yelkadosh Market**: supermarket marketing storefront, Click & Collect (*"Oldindan band qilish"*) pre-order platform, staff picking queue Kanban, owner analytics dashboard, and `aiogram 3` Telegram automation bot.

## Monorepo Layout

```text
yelkadosh_market/
├── backend/            # Django 5 + DRF + SimpleJWT + Celery + PostgreSQL + pytest-django
├── frontend/           # React 18 + Vite + TypeScript + Tailwind + TanStack Query + Recharts
├── bot/                # aiogram 3 + httpx + aiohttp (/notify & webhook) + pytest-asyncio
├── nginx/              # Reverse proxy config (SPA, API, media, Telegram webhook)
├── docker-compose.yml  # postgres, redis, backend, celery-worker, celery-beat, bot, frontend
├── .env.example        # Environment configuration template
└── PROGRESS.md         # Milestone tracking
```

## Quick Start (Docker Compose)

```bash
cp .env.example .env
# Edit .env with strong secrets and Telegram BOT_TOKEN / chat IDs
docker compose up -d --build
docker compose exec backend python manage.py seed_yelkadosh
```

Services:
- Web storefront: `http://localhost/`
- API health check: `http://localhost:8000/api/v1/health/`
- OpenAPI docs: `http://localhost:8000/api/docs/`
- Bot internal health: `http://localhost:8081/health`

## Local Development (Without Docker)

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_yelkadosh
python manage.py runserver
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Telegram Bot
```bash
cd bot
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.main
```

## Demo Accounts (Seeded by `seed_yelkadosh`)

| Role | Phone | Password | Access |
| :--- | :--- | :--- | :--- |
| Owner (`owner`) | `+998901112233` | `Owner123!` | Full `/admin` (Kanban + Analytics + Audit Log + Quick `-25%`) |
| Staff (`staff`) | `+998902223344` | `Staff123!` | `/admin` picking Kanban & stock alerts |
| Customer (`customer`) | `+998903334455` | `Customer123!` | Profile, Loyalty QR (`15 000 so'm` demo cashback), Orders |

Seeded promo code: **`YELKA10`** (10% off).

## Tests & Verification

```bash
# Backend
cd backend && pytest

# Frontend
cd frontend && npx tsc --noEmit && npm test && npm run build

# Bot
cd bot && pytest
```

## Zero-Downtime VPS Deployment Notes

On Contabo VPS (`169.58.58.229`):
- Rebuild only changed services: `docker compose up -d --build <service>`
- Never run destructive volume commands (`docker compose down -v`, `docker system prune -a --volumes`)
- Verify live status before concluding:
  ```bash
  curl -I http://169.58.58.229/
  curl -I http://169.58.58.229/api/v1/health/
  ```
