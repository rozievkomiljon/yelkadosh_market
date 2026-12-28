"""Internal aiohttp webhook receiver (`/notify`, `/health`) and event formatters."""

from __future__ import annotations

import asyncio
import hmac
import logging
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from app.config import Settings
from app.i18n import escape_html, format_som, get_user_lang, status_label
from app.keyboards.staff import order_action_keyboard

logger = logging.getLogger(__name__)

SUPPORTED_EVENTS = frozenset(
    {
        "order_created",
        "order_status_changed",
        "owner_alert",
        "morning_digest",
        "nightly_digest",
        "nasiya_digest",
        "nasiya_reminder",
        "product_request",
    }
)


def verify_service_key(provided: str | None, expected: str | None) -> bool:
    """Verify internal service secret using constant-time comparison."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def _format_order_items(items: list[Any]) -> str:
    if not items:
        return ""
    lines: list[str] = []
    for item in items[:20]:
        if isinstance(item, dict):
            name = item.get("name") or item.get("product_name") or item.get("name_uz") or "—"
            qty = item.get("qty") or item.get("quantity") or 1
            unit = item.get("unit") or ""
            subtotal = item.get("subtotal") or item.get("line_total") or item.get("price")
            qty_txt = f"{qty} {unit}".strip()
            price_txt = f" — {format_som(subtotal)}" if subtotal is not None else ""
            lines.append(f"  • {escape_html(name)} × {escape_html(qty_txt)}{price_txt}")
        else:
            lines.append(f"  • {escape_html(item)}")
    return "\n".join(lines)


def format_order_created(
    payload: dict[str, Any],
    lang: str = "uz",
) -> tuple[str, InlineKeyboardMarkup | None]:
    """Format staff picking card and inline keyboard for `order_created`."""
    code = str(payload.get("order_code") or payload.get("code") or "—")
    status = str(payload.get("status") or "reserved").strip().lower()
    st_label = (
        str(payload["status_label_uz"])
        if lang == "uz" and payload.get("status_label_uz")
        else status_label(status, lang)
    )
    customer = payload.get("customer_name") or payload.get("user_name") or "Mehmon"
    phone = payload.get("phone") or payload.get("customer_phone") or "—"
    pickup_date = payload.get("pickup_date") or ""
    p_start = payload.get("pickup_start_time") or ""
    p_end = payload.get("pickup_end_time") or ""
    slot_txt = (
        payload.get("pickup_time")
        or payload.get("slot")
        or (payload.get("pickup_slot_label_ru") if lang == "ru" else payload.get("pickup_slot_label_uz"))
        or payload.get("pickup_slot_label_uz")
        or ""
    )
    window_txt = f"{p_start}–{p_end}" if (p_start and p_end) else slot_txt
    pickup_time = f"{pickup_date} · {window_txt}".strip(" ·") if pickup_date else window_txt
    raw_pay = str(payload.get("payment_method") or "").strip().lower()
    pay_map_uz = {"cash": "NAQD", "pickup": "NAQD", "card": "KARTA", "nasiya": "NASIYA", "online": "ONLAYN"}
    pay_map_ru = {"cash": "НАЛИЧНЫЕ", "pickup": "НАЛИЧНЫЕ", "card": "КАРТА", "nasiya": "НАСИЕ", "online": "ОНЛАЙН"}
    payment = (pay_map_ru if lang == "ru" else pay_map_uz).get(raw_pay, raw_pay)
    note = payload.get("note") or payload.get("comment") or ""
    total = format_som(payload.get("total", 0))
    items_block = _format_order_items(payload.get("items") or [])

    if lang == "ru":
        lines = [
            f"🆕 <b>Новый заказ: <code>{escape_html(code)}</code></b>",
            f"Статус: <b>{escape_html(st_label)}</b>",
            f"Клиент: {escape_html(customer)}",
            f"Телефон: {escape_html(phone)}",
        ]
        if pickup_time:
            lines.append(f"Время самовывоза: {escape_html(pickup_time)}")
        if payment:
            lines.append(f"Оплата: {escape_html(payment)}")
        if items_block:
            lines.append("\n<b>Состав заказа:</b>\n" + items_block)
        lines.append(f"\nИтого: <b>{total}</b>")
        if note:
            lines.append(f"Комментарий: <i>{escape_html(note)}</i>")
    else:
        lines = [
            f"🆕 <b>Yangi buyurtma: <code>{escape_html(code)}</code></b>",
            f"Holati: <b>{escape_html(st_label)}</b>",
            f"Mijoz: {escape_html(customer)}",
            f"Telefon: {escape_html(phone)}",
        ]
        if pickup_time:
            lines.append(f"Olib ketish vaqti: {escape_html(pickup_time)}")
        if payment:
            lines.append(f"To'lov: {escape_html(payment)}")
        if items_block:
            lines.append("\n<b>Mahsulotlar:</b>\n" + items_block)
        lines.append(f"\nJami: <b>{total}</b>")
        if note:
            lines.append(f"Izoh: <i>{escape_html(note)}</i>")

    markup = order_action_keyboard(code, status, lang=lang)
    return "\n".join(lines), markup


def format_order_status_changed(payload: dict[str, Any], lang: str = "uz") -> str:
    """Format live customer notification for `order_status_changed`."""
    code = str(payload.get("order_code") or payload.get("code") or "—")
    new_status = str(payload.get("status") or payload.get("new_status") or "").strip().lower()
    st_label = (
        str(payload["status_label_uz"])
        if lang == "uz" and payload.get("status_label_uz")
        else status_label(new_status, lang)
    )
    reason = payload.get("reason") or payload.get("cancel_reason") or ""
    total = payload.get("total")
    cashback_earned = payload.get("cashback_earned")
    pickup_date = payload.get("pickup_date") or ""
    p_start = payload.get("pickup_start_time") or ""
    p_end = payload.get("pickup_end_time") or ""
    pickup_line = f"{pickup_date} · {p_start}–{p_end}".strip(" ·") if (pickup_date or (p_start and p_end)) else ""

    emoji_map = {
        "preparing": "📦",
        "ready": "✅",
        "completed": "🎉",
        "cancelled": "❌",
        "canceled": "❌",
        "expired": "⏳",
    }
    emoji = emoji_map.get(new_status, "🔔")

    if lang == "ru":
        lines = [
            f"{emoji} <b>Статус заказа обновлён</b>",
            f"Заказ: <code>{escape_html(code)}</code>",
            f"Новый статус: <b>{escape_html(st_label)}</b>",
        ]
        if new_status == "ready":
            lines.append("Ваш заказ готов к выдаче! Приходите в магазин.")
        if pickup_line:
            lines.append(f"Время самовывоза: <b>{escape_html(pickup_line)}</b>")
        if total is not None:
            lines.append(f"Итого: <b>{format_som(total)}</b>")
        if cashback_earned:
            lines.append(f"Начислено кешбэка: <b>+{format_som(cashback_earned)}</b>")
        if reason:
            lines.append(f"Причина: {escape_html(reason)}")
    else:
        lines = [
            f"{emoji} <b>Buyurtma holati yangilandi</b>",
            f"Buyurtma: <code>{escape_html(code)}</code>",
            f"Yangi holat: <b>{escape_html(st_label)}</b>",
        ]
        if new_status == "ready":
            lines.append("Buyurtmangiz olib ketishga tayyor! Do'konimizga keling.")
        if pickup_line:
            lines.append(f"Olib ketish vaqti: <b>{escape_html(pickup_line)}</b>")
        if total is not None:
            lines.append(f"Jami: <b>{format_som(total)}</b>")
        if cashback_earned:
            lines.append(f"Keshbek qo'shildi: <b>+{format_som(cashback_earned)}</b>")
        if reason:
            lines.append(f"Sabab: {escape_html(reason)}")

    return "\n".join(lines)


def format_owner_alert(payload: dict[str, Any], lang: str = "uz") -> str:
    """Format owner alert for cancellations, quick discounts, low stock, or expiry."""
    alert_type = str(payload.get("alert_type") or payload.get("kind") or "alert").lower()
    icons = {
        "order_cancelled": "❌",
        "cancel": "❌",
        "quick_discount": "🏷",
        "discount": "🏷",
        "low_stock": "⚠️",
        "expiry": "⏳",
        "expiring": "⏳",
        "pos_discount_override": "🏷",
        "pos_refund": "↩️",
        "shift_discrepancy": "🧮",
        "nasiya_limit_override": "📒",
        "payment_paid": "💳",
    }
    default_titles = {
        "uz": {
            "order_cancelled": "Buyurtma bekor qilindi",
            "cancel": "Buyurtma bekor qilindi",
            "quick_discount": "Tezkor chegirma qo'llandi",
            "discount": "Tezkor chegirma qo'llandi",
            "low_stock": "Kam qolgan mahsulot",
            "expiry": "Muddati yaqin mahsulot",
            "expiring": "Muddati yaqin mahsulot",
        },
        "ru": {
            "order_cancelled": "Заказ отменён",
            "cancel": "Заказ отменён",
            "quick_discount": "Применена быстрая скидка",
            "discount": "Применена быстрая скидка",
            "low_stock": "Мало товара на складе",
            "expiry": "Истекает срок годности",
            "expiring": "Истекает срок годности",
        },
    }
    icon = icons.get(alert_type, "🚨")
    fallback_title = default_titles.get(lang, default_titles["uz"]).get(
        alert_type, "Muhim xabar" if lang == "uz" else "Важное уведомление"
    )
    title = payload.get("title") or fallback_title
    message = payload.get("message") or payload.get("body") or ""

    lines = [f"{icon} <b>{escape_html(title)}</b>"]
    if payload.get("order_code"):
        lbl = "Buyurtma" if lang == "uz" else "Заказ"
        lines.append(f"{lbl}: <code>{escape_html(payload['order_code'])}</code>")
    if payload.get("product_name"):
        lbl = "Mahsulot" if lang == "uz" else "Товар"
        lines.append(f"{lbl}: <b>{escape_html(payload['product_name'])}</b>")
    if payload.get("stock_qty") is not None:
        lbl = "Qoldiq" if lang == "uz" else "Остаток"
        lines.append(f"{lbl}: <b>{escape_html(payload['stock_qty'])}</b>")
    if payload.get("discount_percent") is not None:
        lbl = "Chegirma" if lang == "uz" else "Скидка"
        lines.append(f"{lbl}: <b>-{escape_html(payload['discount_percent'])}%</b>")
    if payload.get("new_price") is not None:
        lbl = "Yangi narx" if lang == "uz" else "Новая цена"
        lines.append(f"{lbl}: <b>{format_som(payload['new_price'])}</b>")
    if payload.get("expires_at"):
        lbl = "Muddat" if lang == "uz" else "Срок"
        lines.append(f"{lbl}: {escape_html(payload['expires_at'])}")
    if payload.get("reason"):
        lbl = "Sabab" if lang == "uz" else "Причина"
        lines.append(f"{lbl}: {escape_html(payload['reason'])}")
    if payload.get("actor_name"):
        lbl = "Xodim" if lang == "uz" else "Сотрудник"
        lines.append(f"{lbl}: {escape_html(payload['actor_name'])}")
    if message:
        lines.append(escape_html(message))
    return "\n".join(lines)


def _localized_item_name(item: dict[str, Any], lang: str) -> str:
    if lang == "ru":
        return str(item.get("name_ru") or item.get("name") or item.get("product_name") or item.get("name_uz") or "—")
    return str(item.get("name_uz") or item.get("name") or item.get("product_name") or item.get("name_ru") or "—")


def format_morning_digest(payload: dict[str, Any], lang: str = "uz") -> str:
    """Format daily morning operational digest."""
    date = escape_html(payload.get("date") or "—")
    open_orders = int(payload.get("open_orders_count", payload.get("reserved_count", 0)))
    low_stock = int(payload.get("low_stock_count", 0))
    expiring_items = payload.get("expiring_items") or payload.get("items") or []
    expiring = int(payload.get("expiring_soon_count", payload.get("count", len(expiring_items))))
    active_deals = int(payload.get("active_deals_count", 0))

    if lang == "ru":
        lines = [
            f"🌅 <b>Утренняя сводка ({date})</b>",
            "",
            f"📋 Открытые заказы: <b>{open_orders}</b>",
            f"⚠️ Мало на складе: <b>{low_stock}</b>",
            f"⏳ Скоро истекает: <b>{expiring}</b>",
            f"🔥 Активные акции: <b>{active_deals}</b>",
        ]
    else:
        lines = [
            f"🌅 <b>Ertalabki xulosa ({date})</b>",
            "",
            f"📋 Ochiq buyurtmalar: <b>{open_orders}</b>",
            f"⚠️ Kam qolgan mahsulotlar: <b>{low_stock}</b> ta",
            f"⏳ Muddati yaqin: <b>{expiring}</b> ta",
            f"🔥 Faol aksiyalar: <b>{active_deals}</b> ta",
        ]

    if expiring_items:
        header = "\n<b>Muddati yaqin:</b>" if lang == "uz" else "\n<b>Скоро истекает:</b>"
        lines.append(header)
        for item in expiring_items[:5]:
            if isinstance(item, dict):
                name = _localized_item_name(item, lang)
                exp = item.get("expires_at") or item.get("expiry_date") or ""
                lines.append(f"• {escape_html(name)}" + (f" ({escape_html(exp)})" if exp else ""))
            else:
                lines.append(f"• {escape_html(item)}")

    if payload.get("note"):
        lines.append(f"\n<i>{escape_html(payload['note'])}</i>")

    return "\n".join(lines)


def format_nightly_digest(payload: dict[str, Any], lang: str = "uz") -> str:
    """Format daily nightly closing digest."""
    date = escape_html(payload.get("date") or "—")
    revenue = format_som(payload.get("revenue", 0))
    orders_count = int(payload.get("orders_count", 0))
    completed = int(payload.get("completed_count", 0))
    cancelled = int(payload.get("cancelled_count", 0))
    cashback = format_som(payload.get("cashback_issued", 0))
    low_stock = int(payload.get("low_stock_count", 0))

    if lang == "ru":
        lines = [
            f"🌙 <b>Итоги дня ({date})</b>",
            "",
            f"💵 Выручка: <b>{revenue}</b>",
            f"🧾 Всего заказов: <b>{orders_count}</b>",
            f"✅ Выдано: <b>{completed}</b>",
            f"❌ Отменено: <b>{cancelled}</b>",
            f"🎁 Начислено кешбэка: <b>{cashback}</b>",
            f"⚠️ Мало на складе: <b>{low_stock}</b>",
        ]
        if payload.get("pos_revenue") is not None or payload.get("click_collect_revenue") is not None:
            lines.append(
                f"  • POS: {format_som(payload.get('pos_revenue', 0))} | C&C: {format_som(payload.get('click_collect_revenue', 0))}"
            )
        if payload.get("gross_profit") is not None:
            lines.append(
                f"📈 Валовая прибыль: <b>{format_som(payload.get('gross_profit', 0))}</b> ({payload.get('margin_percent', 0)}%)"
            )
        if payload.get("nasiya_issued_today") is not None or payload.get("nasiya_collected_today") is not None:
            lines.append(
                f"📒 Насие: +{format_som(payload.get('nasiya_issued_today', 0))} / −{format_som(payload.get('nasiya_collected_today', 0))}"
            )
        if payload.get("shift_discrepancy_count"):
            lines.append(
                f"🧮 Расхождения кассы: <b>{format_som(payload.get('shift_discrepancy_net', 0))}</b> ({payload.get('shift_discrepancy_count')})"
            )
        if payload.get("refunds_count"):
            lines.append(f"↩️ Возвраты: {int(payload.get('refunds_count', 0))}")
        top_header = "\n<b>Топ товаров:</b>"
    else:
        lines = [
            f"🌙 <b>Kunlik yakun ({date})</b>",
            "",
            f"💵 Tushum: <b>{revenue}</b>",
            f"🧾 Jami buyurtmalar: <b>{orders_count}</b>",
            f"✅ Topshirildi: <b>{completed}</b>",
            f"❌ Bekor qilindi: <b>{cancelled}</b>",
            f"🎁 Berilgan keshbek: <b>{cashback}</b>",
            f"⚠️ Kam qolgan: <b>{low_stock}</b> ta",
        ]
        if payload.get("pos_revenue") is not None or payload.get("click_collect_revenue") is not None:
            lines.append(
                f"  • POS: {format_som(payload.get('pos_revenue', 0))} | C&C: {format_som(payload.get('click_collect_revenue', 0))}"
            )
        if payload.get("gross_profit") is not None:
            lines.append(
                f"📈 Yalpi foyda: <b>{format_som(payload.get('gross_profit', 0))}</b> ({payload.get('margin_percent', 0)}%)"
            )
        if payload.get("nasiya_issued_today") is not None or payload.get("nasiya_collected_today") is not None:
            lines.append(
                f"📒 Nasiya: +{format_som(payload.get('nasiya_issued_today', 0))} / −{format_som(payload.get('nasiya_collected_today', 0))}"
            )
        if payload.get("shift_discrepancy_count"):
            lines.append(
                f"🧮 Kassa farqi: <b>{format_som(payload.get('shift_discrepancy_net', 0))}</b> ({payload.get('shift_discrepancy_count')} smena)"
            )
        if payload.get("refunds_count"):
            lines.append(f"↩️ Qaytarishlar: {int(payload.get('refunds_count', 0))} ta")
        top_header = "\n<b>Top mahsulotlar:</b>"

    top_products = payload.get("top_products") or []
    if top_products:
        lines.append(top_header)
        for idx, item in enumerate(top_products[:5], start=1):
            if isinstance(item, dict):
                name = _localized_item_name(item, lang)
                qty = item.get("qty_sold") or item.get("qty") or item.get("quantity") or 0
                lines.append(f"{idx}. {escape_html(name)} ({qty}x)")
            else:
                lines.append(f"{idx}. {escape_html(item)}")

    return "\n".join(lines)


def format_nasiya_digest(payload: dict[str, Any], lang: str = "uz") -> str:
    overdue = payload.get("overdue") or []
    due_soon = payload.get("due_soon") or []
    total = format_som(payload.get("total_active_debt", 0))
    if lang == "ru":
        lines = [
            f"📒 <b>Утренняя сводка по насие ({escape_html(payload.get('date') or '—')})</b>",
            f"Общий долг: <b>{total}</b>",
            f"🔴 Просрочено: {len(overdue)} | 🟡 Скоро срок: {len(due_soon)}",
        ]
    else:
        lines = [
            f"📒 <b>Ertalabki nasiya xulosasi ({escape_html(payload.get('date') or '—')})</b>",
            f"Jami qarz: <b>{total}</b>",
            f"🔴 Muddati o'tgan: {len(overdue)} | 🟡 Yaqin: {len(due_soon)}",
        ]
    for acc in (overdue + due_soon)[:10]:
        badge = "🔴" if acc.get("status") == "overdue" else "🟡"
        lines.append(
            f"{badge} {escape_html(acc.get('customer_name') or '—')} — {format_som(acc.get('balance', 0))} ({escape_html(acc.get('next_due_date') or '—')})"
        )
    return "\n".join(lines)


def format_nasiya_reminder(payload: dict[str, Any], lang: str = "uz") -> str:
    name = escape_html(payload.get("customer_name") or "Mijoz")
    bal = format_som(payload.get("balance", 0))
    due = escape_html(payload.get("next_due_date") or "—")
    if lang == "ru":
        return f"🔔 Напоминание Yelkadosh Market\nУважаемый(ая) {name}, сумма к оплате по насие: <b>{bal}</b> (срок: {due})."
    return f"🔔 Yelkadosh Market eslatmasi\nHurmatli {name}, nasiya to'lovi summasi: <b>{bal}</b> (muddat: {due})."


def format_product_request(payload: dict[str, Any], lang: str = "uz") -> str:
    """Concise owner alert for a customer product request (demand capture)."""
    query = escape_html(payload.get("query_text") or "—")
    name = escape_html(payload.get("customer_name") or "")
    phone = escape_html(payload.get("customer_phone") or "")
    count = int(payload.get("count", 1) or 1)

    if lang == "ru":
        lines = [
            "🛒 <b>Новый запрос товара</b>",
            f"Товар: <b>{query}</b>",
        ]
        if name:
            lines.append(f"Клиент: {name}")
        if phone:
            lines.append(f"Телефон: <code>{phone}</code>")
        lines.append(f"Запросов: <b>{count}</b>")
        return "\n".join(lines)

    lines = [
        "🛒 <b>Yangi tovar so'rovi</b>",
        f"Tovar: <b>{query}</b>",
    ]
    if name:
        lines.append(f"Mijoz: {name}")
    if phone:
        lines.append(f"Telefon: <code>{phone}</code>")
    lines.append(f"So'rovlar soni: <b>{count}</b>")
    return "\n".join(lines)


async def _send_safe(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    *,
    max_retries: int = 2,
) -> bool:
    for attempt in range(max_retries + 1):
        try:
            await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
            return True
        except TelegramRetryAfter as exc:
            if attempt >= max_retries:
                logger.warning("Rate limited permanently for chat_id=%s: %s", chat_id, exc)
                return False
            wait_seconds = min(float(getattr(exc, "retry_after", 1.0) or 1.0), 10.0)
            await asyncio.sleep(wait_seconds)
        except TelegramNetworkError as exc:
            if attempt >= max_retries:
                logger.warning("Network error delivering to chat_id=%s: %s", chat_id, exc)
                return False
            await asyncio.sleep(0.5 * (2**attempt))
        except TelegramAPIError as exc:
            logger.warning("Failed to deliver Telegram message to chat_id=%s: %s", chat_id, exc)
            return False
    return False


def _unique_chat_ids(*groups: list[int]) -> list[int]:
    seen: set[int] = set()
    ordered: list[int] = []
    for grp in groups:
        for cid in grp:
            if cid and cid not in seen:
                seen.add(cid)
                ordered.append(int(cid))
    return ordered


async def dispatch_event(
    bot: Bot,
    settings: Settings,
    event_type: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Route and deliver a structured event from Django to Telegram recipients."""
    event = event_type.strip().lower()
    lang = str(payload.get("lang") or settings.default_lang)
    sent = 0
    failed = 0

    if event == "order_created":
        if not settings.staff_group_chat_id:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        text, markup = format_order_created(payload, lang=lang)
        ok = await _send_safe(bot, settings.staff_group_chat_id, text, reply_markup=markup)
        sent += int(ok)
        failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "order_status_changed":
        raw_target = (
            payload.get("telegram_chat_id")
            or payload.get("telegram_id")
            or payload.get("customer_telegram_id")
            or payload.get("chat_id")
            or payload.get("customer_chat_id")
        )
        if not raw_target:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        target_id = int(raw_target)
        customer_lang = payload.get("lang") or get_user_lang(target_id, settings.default_lang)
        text = format_order_status_changed(payload, lang=str(customer_lang))
        ok = await _send_safe(bot, target_id, text)
        sent += int(ok)
        failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "owner_alert":
        text = format_owner_alert(payload, lang=lang)
        staff_targets = (
            [settings.staff_group_chat_id]
            if (payload.get("notify_staff") or payload.get("audience") in ("all", "staff"))
            and settings.staff_group_chat_id
            else []
        )
        owner_targets = (
            list(settings.owner_telegram_ids)
            if payload.get("audience") != "staff"
            else []
        )
        recipients = _unique_chat_ids(owner_targets, staff_targets)
        if not recipients:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        for cid in recipients:
            ok = await _send_safe(bot, cid, text)
            sent += int(ok)
            failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "morning_digest":
        text = format_morning_digest(payload, lang=lang)
        audience = str(payload.get("audience") or "both").lower()
        targets: list[int] = []
        if audience in ("both", "owners", "all"):
            targets.extend(settings.owner_telegram_ids)
        if audience in ("both", "staff", "all") and settings.staff_group_chat_id:
            targets.append(settings.staff_group_chat_id)
        recipients = _unique_chat_ids(targets)
        if not recipients:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        for cid in recipients:
            ok = await _send_safe(bot, cid, text)
            sent += int(ok)
            failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "nightly_digest":
        text = format_nightly_digest(payload, lang=lang)
        audience = str(payload.get("audience") or "owners").lower()
        targets = []
        if audience in ("both", "owners", "all"):
            targets.extend(settings.owner_telegram_ids)
        if (
            audience in ("both", "staff", "all") or payload.get("send_to_staff")
        ) and settings.staff_group_chat_id:
            targets.append(settings.staff_group_chat_id)
        recipients = _unique_chat_ids(targets)
        if not recipients:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        for cid in recipients:
            ok = await _send_safe(bot, cid, text)
            sent += int(ok)
            failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "nasiya_digest":
        text = format_nasiya_digest(payload, lang=lang)
        recipients = _unique_chat_ids(list(settings.owner_telegram_ids))
        if not recipients:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        for cid in recipients:
            ok = await _send_safe(bot, cid, text)
            sent += int(ok)
            failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    if event == "nasiya_reminder":
        chat_id = payload.get("telegram_chat_id")
        if not chat_id:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        target_id = int(chat_id)
        cust_lang = payload.get("lang") or get_user_lang(target_id, settings.default_lang)
        text = format_nasiya_reminder(payload, lang=str(cust_lang))
        ok = await _send_safe(bot, target_id, text)
        return {"event": event, "sent": int(ok), "failed": int(not ok), "skipped": False}

    if event == "product_request":
        text = format_product_request(payload, lang=lang)
        recipients = _unique_chat_ids(list(settings.owner_telegram_ids))
        if not recipients:
            return {"event": event, "sent": 0, "failed": 0, "skipped": True}
        for cid in recipients:
            ok = await _send_safe(bot, cid, text)
            sent += int(ok)
            failed += int(not ok)
        return {"event": event, "sent": sent, "failed": failed, "skipped": False}

    raise ValueError(f"Unsupported event type: {event_type}")


def create_web_app(
    bot: Bot,
    settings: Settings,
    *,
    dispatcher: Dispatcher | None = None,
) -> web.Application:
    """Create aiohttp application serving `/health`, `/notify`, and optional `/tg/webhook`."""
    app = web.Application()
    app["bot"] = bot
    app["settings"] = settings

    async def health_handler(_request: web.Request) -> web.Response:
        return web.json_response({"status": "ok"})

    async def notify_handler(request: web.Request) -> web.Response:
        provided_key = request.headers.get("X-Internal-Service-Key")
        if not verify_service_key(provided_key, settings.internal_service_key):
            logger.warning("Rejected /notify request with invalid service key")
            return web.json_response({"ok": False, "detail": "Forbidden"}, status=403)

        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "detail": "Invalid JSON"}, status=400)

        if not isinstance(body, dict):
            return web.json_response({"ok": False, "detail": "JSON object expected"}, status=400)

        event_type = str(body.get("event") or body.get("event_type") or "").strip().lower()
        if event_type not in SUPPORTED_EVENTS:
            return web.json_response(
                {"ok": False, "detail": f"Unsupported event: {event_type or 'missing'}"},
                status=400,
            )

        payload = body.get("payload")
        if payload is None:
            payload = body.get("data")
        if payload is None:
            payload = {
                k: v for k, v in body.items() if k not in ("event", "event_type")
            }
        if not isinstance(payload, dict):
            return web.json_response({"ok": False, "detail": "Payload must be an object"}, status=400)

        result = await dispatch_event(bot, settings, event_type, payload)
        return web.json_response({"ok": True, **result}, status=200)

    app.router.add_get("/health", health_handler)
    app.router.add_post("/notify", notify_handler)

    if dispatcher is not None:
        webhook_handler = SimpleRequestHandler(
            dispatcher=dispatcher,
            bot=bot,
            secret_token=settings.webhook_secret or None,
        )
        webhook_handler.register(app, path=settings.webhook_path)
        setup_application(app, dispatcher, bot=bot)

    return app
