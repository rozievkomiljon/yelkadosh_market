"""Localization helpers (Uzbek Latin default + Russian) and formatting utilities."""

from __future__ import annotations

import html
from decimal import Decimal, InvalidOperation
from typing import Any

DEFAULT_LANG = "uz"
SUPPORTED_LANGS = ("uz", "ru")

_user_languages: dict[int, str] = {}

STATUS_LABELS: dict[str, dict[str, str]] = {
    "new": {"uz": "Yangi", "ru": "Новый"},
    "pending": {"uz": "Kutilmoqda", "ru": "Ожидается"},
    "received": {"uz": "Qabul qilindi", "ru": "Принят"},
    "reserved": {"uz": "Band qilingan", "ru": "Забронирован"},
    "confirmed": {"uz": "Tasdiqlangan", "ru": "Подтверждён"},
    "preparing": {"uz": "Tayyorlanmoqda", "ru": "Готовится"},
    "ready": {"uz": "Olib ketishga tayyor", "ru": "Готов к выдаче"},
    "completed": {"uz": "Topshirildi", "ru": "Выдан"},
    "cancelled": {"uz": "Bekor qilindi", "ru": "Отменён"},
    "canceled": {"uz": "Bekor qilindi", "ru": "Отменён"},
    "expired": {"uz": "Muddati o'tgan", "ru": "Истёк"},
}

CANCEL_REASONS: dict[str, dict[str, str]] = {
    "out_of_stock": {
        "uz": "Mahsulot tugagan",
        "ru": "Нет в наличии",
    },
    "customer_request": {
        "uz": "Mijoz iltimosiga ko'ra",
        "ru": "По просьбе клиента",
    },
    "no_show": {
        "uz": "Mijoz olib ketmadi",
        "ru": "Клиент не забрал заказ",
    },
    "damaged": {
        "uz": "Yaroqsiz / shikastlangan",
        "ru": "Повреждён / брак",
    },
    "price_error": {
        "uz": "Narx xatosi",
        "ru": "Ошибка цены",
    },
    "custom": {
        "uz": "Boshqa sabab (yozish)",
        "ru": "Другая причина (написать)",
    },
}

STRINGS: dict[str, dict[str, str]] = {
    # Main menu reply keyboard buttons
    "btn_catalog": {"uz": "🛍 Katalog", "ru": "🛍 Каталог"},
    "btn_deals": {"uz": "🔥 Aksiyalar", "ru": "🔥 Акции"},
    "btn_search": {"uz": "🔎 Qidiruv", "ru": "🔎 Поиск"},
    "btn_cashback": {"uz": "💰 Keshbek", "ru": "💰 Кешбэк"},
    "btn_help": {"uz": "ℹ️ Yordam", "ru": "ℹ️ Помощь"},
    # Staff inline buttons
    "btn_staff_prepare": {"uz": "Yig'ishni boshlash", "ru": "Начать сборку"},
    "btn_staff_ready": {"uz": "Tayyor deb belgilash", "ru": "Отметить готовым"},
    "btn_staff_complete": {"uz": "Topshirildi", "ru": "Выдан"},
    "btn_staff_cancel": {"uz": "Bekor qilish", "ru": "Отменить"},
    "btn_staff_back": {"uz": "⬅️ Ortga", "ru": "⬅️ Назад"},
    "btn_open_order": {"uz": "Buyurtmani ko'rish", "ru": "Открыть заказ"},
    "btn_all_deals": {"uz": "🔥 Tezkor sotuv", "ru": "🔥 Быстрая распродажа"},
    # Start & link
    "welcome": {
        "uz": (
            "Assalomu alaykum, <b>{name}</b>!\n"
            "<b>Yelkadosh Market</b> rasmiy botiga xush kelibsiz.\n\n"
            "Bu yerda siz mahsulotlarni ko'rishingiz, tezkor aksiyalarni topishingiz, "
            "keshbek balansingizni tekshirishingiz va buyurtma holatini jonli kuzatishingiz mumkin."
        ),
        "ru": (
            "Здравствуйте, <b>{name}</b>!\n"
            "Добро пожаловать в официальный бот <b>Yelkadosh Market</b>.\n\n"
            "Здесь можно смотреть каталог, находить акции, проверять кешбэк "
            "и получать живые уведомления о статусе заказов."
        ),
    },
    "order_linked_card": {
        "uz": (
            "🔔 <b>Buyurtma kuzatuvga ulandi!</b>\n\n"
            "Buyurtma: <code>{order_code}</code>\n"
            "Holati: <b>{status_label}</b>\n"
            "Jami: <b>{total}</b>\n"
            "{cashback_line}"
            "\nHolat o'zgarganda sizga shu yerda xabar beramiz."
        ),
        "ru": (
            "🔔 <b>Уведомления по заказу подключены!</b>\n\n"
            "Заказ: <code>{order_code}</code>\n"
            "Статус: <b>{status_label}</b>\n"
            "Итого: <b>{total}</b>\n"
            "{cashback_line}"
            "\nМы сообщим здесь при каждом изменении статуса."
        ),
    },
    "order_link_not_found": {
        "uz": (
            "ℹ️ <code>{order_code}</code> raqamli buyurtma topilmadi yoki bog'lab bo'lmadi. "
            "Buyurtma raqamini tekshirib qayta urinib ko'ring."
        ),
        "ru": (
            "ℹ️ Заказ <code>{order_code}</code> не найден или не удалось привязать. "
            "Проверьте номер заказа и попробуйте снова."
        ),
    },
    "cashback_balance_inline": {
        "uz": "Keshbek balansi: <b>{balance}</b>\n",
        "ru": "Баланс кешбэка: <b>{balance}</b>\n",
    },
    "phone_linked_ok": {
        "uz": "✅ Telefon raqamingiz bog'landi. Keshbek balansi: <b>{balance}</b>",
        "ru": "✅ Номер телефона привязан. Баланс кешбэка: <b>{balance}</b>",
    },
    "phone_link_owner_mismatch": {
        "uz": "⚠️ Faqat o'zingizning Telegram telefon raqamingizni yuborishingiz mumkin.",
        "ru": "⚠️ Можно отправить только собственный номер Telegram.",
    },
    # Help & language
    "help_text": {
        "uz": (
            "ℹ️ <b>Yelkadosh Market — Yordam</b>\n\n"
            "📍 Manzil: {address}\n"
            "🕒 Ish vaqti: {hours}\n"
            "📞 Telefon: {phone}\n"
            "📸 Instagram: {instagram}\n\n"
            "Buyurtmani kuzatish uchun saytdagi Telegram havolani bosing yoki "
            "<code>/start order_YM-104</code> buyrug'idan foydalaning."
        ),
        "ru": (
            "ℹ️ <b>Yelkadosh Market — Помощь</b>\n\n"
            "📍 Адрес: {address}\n"
            "🕒 Часы работы: {hours}\n"
            "📞 Телефон: {phone}\n"
            "📸 Instagram: {instagram}\n\n"
            "Чтобы отслеживать заказ, перейдите по ссылке с сайта или отправьте "
            "<code>/start order_YM-104</code>."
        ),
    },
    "lang_prompt": {
        "uz": "Tilni tanlang / Выберите язык:",
        "ru": "Выберите язык / Tilni tanlang:",
    },
    "lang_updated": {
        "uz": "✅ Til o'zbekchaga o'zgartirildi.",
        "ru": "✅ Язык изменён на русский.",
    },
    # Catalog & search
    "catalog_choose_category": {
        "uz": "🛍 <b>Katalog</b>\nBo'limni tanlang:",
        "ru": "🛍 <b>Каталог</b>\nВыберите категорию:",
    },
    "catalog_empty": {
        "uz": "Hozircha bu bo'limda mahsulotlar mavjud emas.",
        "ru": "В этой категории пока нет товаров.",
    },
    "deals_header": {
        "uz": "🔥 <b>Aksiyalar / Tezkor sotuv</b>\n",
        "ru": "🔥 <b>Акции / Быстрая распродажа</b>\n",
    },
    "deals_empty": {
        "uz": "Hozircha faol aksiyalar yo'q. Keyinroq qayta tekshiring!",
        "ru": "Сейчас активных акций нет. Загляните позже!",
    },
    "search_prompt": {
        "uz": "🔎 Qidirilayotgan mahsulot nomini yozing (masalan: <i>sut</i>, <i>non</i>, <i>choy</i>):",
        "ru": "🔎 Введите название товара для поиска (например: <i>молоко</i>, <i>хлеб</i>, <i>чай</i>):",
    },
    "search_header": {
        "uz": "🔎 Qidiruv natijalari: <b>{query}</b>\n",
        "ru": "🔎 Результаты поиска: <b>{query}</b>\n",
    },
    "search_empty": {
        "uz": "«{query}» bo'yicha hech narsa topilmadi.",
        "ru": "По запросу «{query}» ничего не найдено.",
    },
    "search_too_short": {
        "uz": "Iltimos, kamida 2 ta belgi kiriting.",
        "ru": "Введите хотя бы 2 символа.",
    },
    "stock_in": {"uz": "Mavjud: {qty}", "ru": "В наличии: {qty}"},
    "stock_out": {"uz": "Tugagan", "ru": "Нет в наличии"},
    # Cashback
    "cashback_not_linked": {
        "uz": (
            "💰 <b>Keshbek</b>\n\n"
            "Hisobingiz hali do'kon profili bilan bog'lanmagan.\n"
            "Birinchi buyurtmangizdan so'ng Telegram havolani bosing — keshbek avtomatik shu yerda ko'rinadi."
        ),
        "ru": (
            "💰 <b>Кешбэк</b>\n\n"
            "Ваш Telegram ещё не привязан к профилю магазина.\n"
            "После первого заказа перейдите по ссылке из сайта — кешбэк отобразится здесь."
        ),
    },
    "cashback_summary": {
        "uz": (
            "💰 <b>Keshbek balansingiz</b>\n"
            "Mijoz: <b>{name}</b>\n"
            "Balans: <b>{balance}</b>\n"
        ),
        "ru": (
            "💰 <b>Ваш баланс кешбэка</b>\n"
            "Клиент: <b>{name}</b>\n"
            "Баланс: <b>{balance}</b>\n"
        ),
    },
    "cashback_recent_header": {
        "uz": "\n<b>So'nggi amallar:</b>",
        "ru": "\n<b>Последние операции:</b>",
    },
    "cashback_no_tx": {
        "uz": "\nHozircha tranzaksiyalar yo'q.",
        "ru": "\nОпераций пока нет.",
    },
    # Staff flows
    "staff_unauthorized": {
        "uz": "⛔ Ruxsat yo'q. Bu amal faqat xodimlar guruhi yoki do'kon egasi uchun.",
        "ru": "⛔ Нет доступа. Это действие доступно только сотрудникам или владельцу.",
    },
    "staff_cancel_menu": {
        "uz": "❌ <code>{order_code}</code> buyurtmani bekor qilish sababini tanlang:",
        "ru": "❌ Выберите причину отмены заказа <code>{order_code}</code>:",
    },
    "staff_custom_reason_prompt": {
        "uz": (
            "✍️ <code>{order_code}</code> buyurtma uchun bekor qilish sababini shu chatga yozib yuboring "
            "(bekor qilish uchun /cancel):"
        ),
        "ru": (
            "✍️ Напишите причину отмены для заказа <code>{order_code}</code> "
            "(для выхода отправьте /cancel):"
        ),
    },
    "staff_custom_reason_cancelled": {
        "uz": "Bekor qilish amali to'xtatildi.",
        "ru": "Отмена прервана.",
    },
    "staff_updated_toast": {
        "uz": "✅ {order_code}: {status_label}",
        "ru": "✅ {order_code}: {status_label}",
    },
    "staff_stale_toast": {
        "uz": "ℹ️ Buyurtma holati allaqachon o'zgargan: {detail}",
        "ru": "ℹ️ Статус заказа уже изменён: {detail}",
    },
    "staff_custom_done": {
        "uz": "✅ <code>{order_code}</code> bekor qilindi. Sabab: {reason}",
        "ru": "✅ Заказ <code>{order_code}</code> отменён. Причина: {reason}",
    },
    # Owner /today
    "owner_unauthorized": {
        "uz": "⛔ Bu buyruq faqat do'kon egasi uchun.",
        "ru": "⛔ Эта команда доступна только владельцу магазина.",
    },
    "owner_today_report": {
        "uz": (
            "📊 <b>Bugungi hisobot ({date})</b>\n\n"
            "💵 Tushum: <b>{revenue}</b>\n"
            "🧾 Jami buyurtmalar: <b>{orders_count}</b>\n"
            "✅ Topshirildi: <b>{completed_count}</b>\n"
            "🟡 Band / jarayonda: <b>{reserved_count}</b>\n"
            "❌ Bekor qilindi: <b>{cancelled_count}</b>\n"
            "🎁 Berilgan keshbek: <b>{cashback_issued}</b>\n"
            "⚠️ Kam qolgan: <b>{low_stock_count}</b> ta\n"
            "⏳ Muddati yaqin: <b>{expiring_soon_count}</b> ta"
            "{top_section}"
        ),
        "ru": (
            "📊 <b>Отчёт за сегодня ({date})</b>\n\n"
            "💵 Выручка: <b>{revenue}</b>\n"
            "🧾 Всего заказов: <b>{orders_count}</b>\n"
            "✅ Выдано: <b>{completed_count}</b>\n"
            "🟡 В резерве / работе: <b>{reserved_count}</b>\n"
            "❌ Отменено: <b>{cancelled_count}</b>\n"
            "🎁 Начислено кешбэка: <b>{cashback_issued}</b>\n"
            "⚠️ Мало на складе: <b>{low_stock_count}</b>\n"
            "⏳ Скоро истекает: <b>{expiring_soon_count}</b>"
            "{top_section}"
        ),
    },
    "owner_top_header": {
        "uz": "\n\n<b>Top mahsulotlar:</b>",
        "ru": "\n\n<b>Топ товаров:</b>",
    },
    # Errors & throttling
    "api_error": {
        "uz": "⚠️ Server bilan bog'lanishda xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring.",
        "ru": "⚠️ Ошибка связи с сервером. Попробуйте немного позже.",
    },
    "throttled": {
        "uz": "⏳ Biroz shoshmang...",
        "ru": "⏳ Подождите секунду...",
    },
}


def normalize_lang(lang: str | None) -> str:
    """Return normalized supported language code ('uz' or 'ru')."""
    if not lang:
        return DEFAULT_LANG
    code = lang.strip().lower()[:2]
    return code if code in SUPPORTED_LANGS else DEFAULT_LANG


def get_user_lang(user_id: int | None, default: str = DEFAULT_LANG) -> str:
    """Get stored language preference for a Telegram user."""
    if user_id is None:
        return normalize_lang(default)
    return _user_languages.get(user_id, normalize_lang(default))


def set_user_lang(user_id: int, lang: str) -> str:
    """Store language preference for a Telegram user and return normalized code."""
    normalized = normalize_lang(lang)
    _user_languages[user_id] = normalized
    return normalized


def clear_user_langs() -> None:
    """Reset in-memory language preferences (used in tests)."""
    _user_languages.clear()


def escape_html(value: Any) -> str:
    """Escape dynamic text safely for Telegram HTML parse mode."""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def format_som(amount: int | float | Decimal | str | None) -> str:
    """Format monetary value in Uzbek som, e.g. `14 000 so'm`."""
    if amount is None or amount == "":
        return "0 so'm"
    try:
        dec = Decimal(str(amount).replace(" ", "").replace(",", "."))
    except (InvalidOperation, ValueError):
        return f"{amount} so'm"
    negative = dec < 0
    integer_value = int(abs(dec).to_integral_value())
    grouped = f"{integer_value:,}".replace(",", " ")
    sign = "-" if negative else ""
    return f"{sign}{grouped} so'm"


def status_label(status: str | None, lang: str = DEFAULT_LANG) -> str:
    """Return localized display label for an order status."""
    code = (status or "new").strip().lower()
    entry = STATUS_LABELS.get(code)
    norm_lang = normalize_lang(lang)
    if entry:
        return entry[norm_lang]
    return code.replace("_", " ").title()


def cancel_reason_label(code: str | None, lang: str = DEFAULT_LANG) -> str:
    """Return localized label for a cancel reason code."""
    key = (code or "").strip().lower()
    entry = CANCEL_REASONS.get(key)
    norm_lang = normalize_lang(lang)
    if entry:
        return entry[norm_lang]
    return code or ""


def t(key: str, lang: str = DEFAULT_LANG, **kwargs: Any) -> str:
    """Look up and format a localized string."""
    norm_lang = normalize_lang(lang)
    entry = STRINGS.get(key)
    if not entry:
        return key
    template = entry.get(norm_lang) or entry[DEFAULT_LANG]
    if kwargs:
        return template.format(**kwargs)
    return template
