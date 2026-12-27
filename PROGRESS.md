# Yelkadosh Market — PROGRESS.md

## Maqsad
**Yelkadosh Market** (`@yelkadosh_market_`) uchun to'liq MVP tizimini yaratish:
- Marketing veb-sayti va Click & Collect (*"Oldindan band qilish"*) platformasi
- Xodimlar yig'ish navbati (Kanban) va egasi tahlil paneli
- `aiogram 3` Telegram avtomatlashtirish boti (mijoz, xodimlar guruhi, egasi)
- Django 5 + DRF + PostgreSQL + Celery + Redis backend
- React (Vite) + TypeScript + Tailwind CSS frontend

## Bajarildi
- Loyiha rejasi (`implementation_plan.md`) tayyorlandi va tasdiqlandi.
- Monorepo ildiz konfiguratsiyalari yaratildi (`docker-compose.yml`, `.env.example`, `.gitignore`, `nginx/default.conf`, `README.md`).
- **Backend (`backend/`)**:
  - 8 ta Django ilovasi: `core`, `accounts`, `catalog`, `orders`, `loyalty`, `audit`, `notifications`, `analytics`.
  - Migratsiyalar yaratildi va qo'llandi; `seed_yelkadosh` idempotent ishlaydi (7 kategoriya, 18 mahsulot, 20 zaxira partiyasi, 4 pickup slot, `YELKA10`, 10 buyurtma, 3 demo hisob).
  - Concurrency-safe FEFO zaxira band qilish (`transaction.atomic()` + `select_for_update()`), `PickupSlot` va `User` qator qulfi, `Idempotency-Key` `IntegrityError` himoyasi, append-only `CashbackTransaction` (takroriy `EARN`/`REFUND` himoyasi) va `AuditLog`.
  - Celery Beat vazifalari: 08:00 muddati yaqin / kam qolgan tovarlar skaneri (`morning_digest` & `owner_alert` payloadlari bot bilan to'liq moslashtirildi), 23:05 kunlik hisobot (`Asia/Tashkent`).
  - OpenAPI sxema (`/api/schema/`) va Swagger UI (`/api/docs/`) `200 OK`.
  - `pytest`: **22/22 PASS (0 failed)**.
- **Frontend (`frontend/`)**:
  - `src/styles/tokens.css` va `tailwind.config.ts` (brand green `#16A34A`, amber `#F59E0B`, slate `#0F172A`, `Plus Jakarta Sans` + `Inter`, `tabular-nums`, `44px` touch target).
  - To'liq UZ/RU i18n (`uz` standart) va backend/frontend kontrakt normalizatorlari (`received`, `pickup`, FEFO expiry pill, savings, cashback ledger).
  - UI va domain komponentlar to'plami hamda barcha 9 ta sahifa (`/`, `/catalog`, `/products/:slug`, `/promos`, Cart/Checkout drawer, `/orders/:code`, `/profile`, `/admin` Kanban operator workbench + Egasi paneli + `-25%` ta'sir ko'rinishi + AuditLog diff, `/design-system`).
  - `npx tsc --noEmit` toza, `npm run build` toza, Vitest: **23/23 PASS**.
- **Bot (`bot/`)**:
  - `aiogram 3` + `httpx` (`X-Internal-Service-Key` + `X-Telegram-User-Id`, GET 429/502/503/504 retry backoff) + `aiohttp` (`/notify` `TelegramRetryAfter`/`TelegramNetworkError` retry bilan, `/health`, `/tg/webhook`).
  - Django `telegram_chat_id`, `pickup_slot_label_uz/ru`, `morning_digest` (`count`/`items`), `nightly_digest` (`name_uz/ru`, `qty_sold`) bilan to'liq UZ/RU moslik.
  - `compileall` toza, `pytest`: **22/22 PASS**.
- **CI, Backup va Operatsion hujjatlar**:
  - `.github/workflows/ci.yml` (PostgreSQL 16 + Redis 7 servislari bilan backend, frontend, bot CI).
  - `scripts/db_backup_restore.sh` (xavfsiz `pg_dump` zaxira va vaqtinchalik bazaga dry-run tiklash skripti).
  - `docs/OPERATIONS.md` (`.env` sirlari, servis healthcheck jadvali, zero-downtime rollout yo'riqnomasi).
  - GitHub PR #1 (`feat/pro-ui-automation` -> `main`): https://github.com/rozievkomiljon/yelkadosh_market/pull/1
- **Xavfsizlik va sifat tekshiruvi**:
  - 208 ta loyiha faylida AI atributsiya izlari yo'qligi tasdiqlandi (`ZERO_AI_ATTRIBUTION_CLEAN`).
  - Git muallifi: `Komiljon Roziyev <kruziyev0@gmail.com>`.

## Jarayonda
- Yo'q — MVP ishlab chiqish va avtomatlashtirilgan tekshiruvlar yakunlandi.

## Keyingi qadamlar
1. Haqiqiy `.env` qiymatlarini kiritish (`BOT_TOKEN`, `STAFF_GROUP_CHAT_ID`, `OWNER_TELEGRAM_IDS`, `DJANGO_SECRET_KEY`, `INTERNAL_SERVICE_KEY`).
2. Docker muhiti yoki Contabo VPS (`169.58.58.229`) da `docker compose up -d --build` bilan ko'tarish va `seed_yelkadosh` ishga tushirish.
3. Nginx va `/api/v1/health/` endpointlaridan `200 OK` javobini tasdiqlash.
4. Ixtiyoriy: Payme/Click to'lov va Eskiz.uz SMS adapterlarini ulash.

## Muhim qarorlar
- Standart til: **O'zbek (lotin)** (`uz`), **UZ | RU** almashtirgich bilan.
- Valyuta: butun `so'm` (`14 000 so'm`, `tabular-nums`).
- Zaxira boshqaruvi: `transaction.atomic()` + `select_for_update()` + FEFO (`OrderItemBatch` orqali bekor qilinganda aniq partiyaga qaytariladi).
- `CashbackTransaction` va `AuditLog`: faqat qo'shish (append-only) rejimida.
- Bot <-> Django aloqasi: `X-Internal-Service-Key` bilan himoyalangan `/api/v1/internal/bot/*` endpointlar orqali.
- Mahalliy muhitda Docker o'rnatilmaganligi sababli `backend` dev/test rejimida SQLite fallback bilan ishlaydi; ishlab chiqarish/Docker muhitida qat'iy PostgreSQL 16 + Redis 7 ishlatiladi.
