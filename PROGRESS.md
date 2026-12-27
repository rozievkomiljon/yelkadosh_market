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
  - Concurrency-safe FEFO zaxira band qilish (`transaction.atomic()` + `select_for_update()`), `Idempotency-Key`, append-only `CashbackTransaction` va `AuditLog`.
  - Celery Beat vazifalari: 08:00 muddati yaqin / kam qolgan tovarlar skaneri, 23:05 kunlik hisobot (`Asia/Tashkent`).
  - OpenAPI sxema (`/api/schema/`) va Swagger UI (`/api/docs/`) `200 OK`.
  - `pytest`: **18/18 PASS (0 failed, 0 warnings)**.
- **Frontend (`frontend/`)**:
  - `src/styles/tokens.css` va `tailwind.config.ts` (brand green `#16A34A`, amber `#F59E0B`, slate `#0F172A`, `Plus Jakarta Sans` + `Inter`, `tabular-nums`, `44px` touch target).
  - To'liq UZ/RU i18n (`uz` standart).
  - UI va domain komponentlar to'plami hamda barcha 9 ta sahifa (`/`, `/catalog`, `/products/:slug`, `/promos`, Cart/Checkout drawer, `/orders/:code`, `/profile`, `/admin` Kanban + Egasi paneli, `/design-system`).
  - Local dev (`vite.config.ts`) va Docker (`frontend/nginx.conf`) uchun `/static/` proksi qo'shildi.
  - `npx tsc --noEmit` toza, `npm run build` toza, Vitest: **18/18 PASS**.
- **Bot (`bot/`)**:
  - `aiogram 3` + `httpx` (`X-Internal-Service-Key` + `X-Telegram-User-Id`) + `aiohttp` (`/notify`, `/health`, `/tg/webhook`).
  - Mijoz (deep-link `/start order_YM-104`, katalog, aksiyalar, qidiruv, keshbek), xodimlar guruhi (inline tugmalar + bekor qilish sababi FSM), egasi (`/today`) rejimlari.
  - Status yorliqlari veb Kanban bilan 1:1 moslashtirildi (`received` = `Qabul qilindi`, `preparing` = `Tayyorlanmoqda`).
  - `compileall` toza, `pytest`: **20/20 PASS**.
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
