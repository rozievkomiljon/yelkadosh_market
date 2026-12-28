# Yelkadosh Market — PROGRESS.md

## Maqsad
**Yelkadosh Market** (`@yelkadosh_market_`) uchun to'liq supermarket avtomatlashtirish tizimini yaratish:
- Marketing veb-sayti va Click & Collect (*"Oldindan band qilish"*) platformasi
- Shtrix-kod, yetkazib beruvchilar va Excel/CSV ommaviy import (`kirim`)
- Tezkor kassa (`/pos`), smena nazorati va termal chek (`58mm`/`80mm`)
- Append-only Nasiya (mijoz qarzlari) daftari va `09:00` Telegram eslatmalar
- Click / Payme / Sandbox onlayn to'lov adapterlari (imzolangan idempotent webhooklar)
- Haqiqiy FEFO P&L moliya tahlili, o'lik zaxira hisoboti va CSV/Excel eksport
- `aiogram 3` Telegram bot + ixtiyoriy AI savdo assistenti va `/shift`, `/nasiya`, `/profit` buyruqlari

## Bajarildi
- **MVP poydevor (PR #1, `d513310`)**:
  - 8 ta bazaviy Django ilovasi, React/Tailwind/i18n frontend, `aiogram 3` bot, CI, backup skriptlari, **67/67** test yashil.
- **1-bosqich — Shtrix-kod, Excel/CSV Import & Kirim (`ff3f4d9`)**:
  - `Product.barcode`, `Product.sku`, `Product.cost_price`, `StockBatch.batch_code` migratsiyasi va `/api/v1/products/barcode/<barcode>/`.
  - `procurement` ilovasi (`Supplier`, `GoodsReceipt`, `GoodsReceiptItem`) — `draft` → `posted` atomik `StockBatch` yaratish va `AuditLog`.
  - Ikki bosqichli `.csv`/`.xlsx` katalog importi (`dry_run` → `commit`).
  - `/admin` ichida **Kirim** tabi va **Excel/CSV Import** modali.
- **2-bosqich — POS (Kassa) & Smena nazorati (`58a2373`)**:
  - `User.pos_pin_hash` + `POST /api/v1/owner/pos-pin/`.
  - `pos` ilovasi (`CashShift`, `PosSale`, `PosSaleItem`, `PosSaleBatch`, `PosPayment`): majburiy ochiq smena, FEFO `select_for_update()` zaxira yechish, `10%` chegirma chegarasi + egasi PIN tasdig'i, aniq partiyaga qaytarish (refund), smena yopish farqi va tezkor Telegram ogohlantirish.
  - `/pos` klaviatura-ustuvor interfeysi (shtrix-kod skaneri, `F2`, `F4`, `F9` hold/resume) va `58mm`/`80mm` termal chek.
- **3-bosqich — Nasiya daftari (`c5e4680`)**:
  - `nasiya` ilovasi (`CreditAccount`, append-only `CreditTransaction`): kredit limit nazorati, egasi PIN override, atomik va idempotent qarz to'lash (`cash` to'lov faol smenaga qo'shiladi).
  - Celery Beat `09:00` (`scan_nasiya_due_task`) — `<= 2 kun` va muddati o'tgan qarzdorlar bo'yicha egasi/mijoz Telegram xabarnomasi.
  - `/admin` **Nasiya** tabi va `/pos` to'lov modalida Nasiya mijoz tanlash.
- **4-bosqich — Onlayn to'lovlar (Click / Payme / Sandbox) (`540fcec`)**:
  - `payments` ilovasi (`PaymentTransaction`, `ClickAdapter`, `PaymeAdapter`, `SandboxAdapter`).
  - Imzolangan idempotent webhooklar (`click`, `payme`, `sandbox`), avtomatik `paid` + `preparing` o'tish va xodimlar guruhiga xabar.
- **5-bosqich — Haqiqiy P&L Moliya Tahlili (`61fecc3`)**:
  - Haqiqiy `StockBatch.cost_price` bo'yicha Revenue − COGS = Gross Profit, Margin %, POS vs Click&Collect taqsimoti, o'lik zaxira (`14+ kun`), kassa farqlari va CSV/Excel eksport.
  - `/admin` Egasi panelida `Bugun | 7 kun | 30 kun` filtri, grafik va eksport tugmalari.
- **6-bosqich — Telegram AI Savdo & Egasi Buyruqlari**:
  - Ichki Django API (`/internal/bot/orders/draft/`, `/owner/shift/`, `/owner/nasiya/`, `/owner/profit/`).
  - `bot/app/ai_sales.py` (qatiy function calling + LLM kaliti bo'lmaganda/timeoutda deterministik fallback) va `ai_assistant.py` (tasdiqlash tugmasi bilan).
  - Egasi uchun `/shift`, `/nasiya`, `/profit` buyruqlari va yangilangan `23:05` tungi hisobot.
- **7-bosqich — To'liq tekshiruv va hujjatlar**:
  - `.env.example`, `docs/OPERATIONS.md`, `PROGRESS.md` yangilandi; barcha backend, frontend va bot testlari muvaffaqiyatli yakunlandi.
- **8-bosqich — Uzum-style bannerlar, tezkor plitkalar, WebP, kesh va PWA (`feat/uzum-style-banners-and-perf`)**:
  - `catalog.Banner` modeli (`title_uz/ru`, `subtitle_uz/ru`, `cta_text_uz/ru`, `cta_url`, `desktop_image`, `mobile_image`, `bg_color`, `sort_order`, `starts_at`, `ends_at`, `is_active`), `0003_banner` migratsiyasi va 3 ta standart o'zbek/rus banner (`seed_yelkadosh`).
  - `GET /api/v1/banners/` (Redis/locmem 120s kesh + `save`/`delete`/signal invalidatsiyasi + real vaqt sana filtri) va `/api/v1/admin/banners/` CRUD + `reorder` (`staff`/`owner` RBAC + `AuditLog`).
  - `Pillow` asosida xavfsiz WebP siqish (`quality=82`, bannerlar `≤1400px` / mobil va mahsulotlar `≤800px`) va `POST /api/v1/admin/products/<pk>/image/`.
  - Frontend: `HeroBannerCarousel` (swipe, auto-play, hover-pause, dots, arrows, 1-slaydda `fetchpriority="high"`, qolganlarida `loading="lazy"`), 6 ta `QuickTilesStrip`, `CartDrawer` promokod/keshbek progress bari va kategoriya bo'yicha upsell chiplari.
  - PWA: `manifest.webmanifest`, `icon.svg`, `icon-192.png`, `icon-512.png`, `apple-touch-icon.png` va `#16A34A` `theme-color`.
  - `/admin` ichida **Bannerlar** boshqaruv tabi (yaratish, tahrirlash, faol/noaktiv, tartiblash, o'chirish va jonli ko'rinish).

- **Growth & Resilience v2 (PR #6, `feat/growth-resilience-v2`)**:
  - **1-bosqich — SEO (`2dcaeec`)**: OpenGraph/Twitter previewlar, brendlangan og-cover, dinamik `sitemap.xml` va `robots.txt`, har bir route uchun sarlavhalar.
  - **2-bosqich — Tayyor to'plamlar (`5d2c718`)**: Bundle kombolari jonli FEFO mavjudligi bilan, 120s kesh, admin CRUD, seed kombolar va storefront bo'limlari.
  - **3-bosqich — Tovar so'rovlari (`7e80cf0`)**: dedup, throttling, egasi Telegram ogohlantirishi, bo'sh qidiruv formasi va admin kuzatuvi.
  - **4-bosqich — Haftalik savat & oflayn POS (`a6f5891`)**: `GET /api/v1/accounts/top-items/` (shaxsiy top-buyurtmalar, ommabop fallback, faqat zaxiradagi tovarlar) va `WeeklyCartStrip` bir bosishda savatga; POS oflayn navbati (`localStorage`, Idempotency-Key qayta ishlatiladi, `online` hodisasida avtosinxronlash).
  - **5-bosqich — Production ops (`3b5f03f`)**: provayder-agnostik SMS adapterlar (`ConsoleSmsAdapter`, `EskizSmsAdapter` stub; `SMS_ENABLED=false` standart), ixtiyoriy Sentry init (`SENTRY_DSN` bo'sh bo'lmasa; `sentry-sdk` o'rnatilmagan bo'lsa ham xavfsiz), `db_backup_restore.sh backup --upload-telegram` (`BACKUP_TELEGRAM_BOT_TOKEN` / `BACKUP_TELEGRAM_CHAT_ID`).
  - **6-bosqich — To'liq tekshiruv va hujjatlar**: lokal (Docker'siz, SQLite) backend **78/78**, frontend **49/49** (+ `tsc` va production build), bot **33/33** — jami **160** test yashil; `.env.example`, `docs/DEPLOY_NO_DOCKER.md` yangilandi; CI (PostgreSQL 16 + Redis 7) PR #6 da tekshiriladi.

## Jarayonda
- PR #6 (`feat/growth-resilience-v2` → `main`) ochilib, GitHub Actions CI (Backend PostgreSQL 16 + Redis 7, Frontend, Bot) yashil bo'lishi kutilmoqda.

## Keyingi qadamlar
1. PR #6 ni yashil CI bilan `main` ga merge qilish.
2. Production `.env` sirlarini kiritish (`BOT_TOKEN`, `CLICK_*`, `PAYME_*`, ixtiyoriy `AI_BOT_ENABLED` + `LLM_API_KEY`, `SENTRY_DSN`, `SMS_ENABLED` + `ESKIZ_*`).
3. Do'kon egasi uchun POS PIN kodini o'rnatish (`POST /api/v1/owner/pos-pin/`).
4. Backup cron sozlash: `scripts/db_backup_restore.sh backup --upload-telegram` (`BACKUP_TELEGRAM_BOT_TOKEN`, `BACKUP_TELEGRAM_CHAT_ID`).

## Muhim qarorlar
- Standart til: **O'zbek (lotin)** (`uz`), **UZ | RU** almashtirgich bilan; valyuta: butun `so'm` (`tabular-nums`).
- Lock tartibi (deadlock oldini olish): `CashShift` → `Product` (sorted `id`) → `StockBatch` (FEFO) → `CreditAccount`.
- Append-only jurnallar: `AuditLog`, `CashbackTransaction`, `CreditTransaction`.
- Kassir chegirma limiti: `10%` (yuqorisi uchun egasi JWT/PIN); POS refund uchun egasi tasdig'i majburiy.
- `PAYMENT_SANDBOX=false` standart — ishlab chiqarishda faqat imzolangan Click/Payme webhooklari ishlaydi.
