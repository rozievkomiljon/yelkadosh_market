"""Owner-only reporting command handlers."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import escape_html, format_som, get_user_lang, t
from app.middlewares.auth import is_owner

logger = logging.getLogger(__name__)
router = Router(name="owner")


def format_today_report(data: dict[str, Any], lang: str = "uz") -> str:
    """Format owner `/today` report payload into clean Telegram HTML."""
    top_products = data.get("top_products") or []
    top_section = ""
    if top_products:
        lines = [t("owner_top_header", lang)]
        for idx, item in enumerate(top_products[:5], start=1):
            if isinstance(item, dict):
                name = item.get("name") or item.get("name_uz") or item.get("product_name") or "—"
                qty = item.get("qty") or item.get("quantity") or item.get("count") or 0
                rev = item.get("revenue") or item.get("total")
                rev_part = f" — {format_som(rev)}" if rev is not None else ""
                lines.append(f"{idx}. {escape_html(name)} ({qty}x){rev_part}")
            else:
                lines.append(f"{idx}. {escape_html(item)}")
        top_section = "\n".join(lines)

    return t(
        "owner_today_report",
        lang,
        date=escape_html(data.get("date") or "—"),
        revenue=format_som(data.get("revenue", 0)),
        orders_count=int(data.get("orders_count", 0)),
        completed_count=int(data.get("completed_count", 0)),
        reserved_count=int(data.get("reserved_count", 0)),
        cancelled_count=int(data.get("cancelled_count", 0)),
        cashback_issued=format_som(data.get("cashback_issued", 0)),
        low_stock_count=int(data.get("low_stock_count", 0)),
        expiring_soon_count=int(data.get("expiring_soon_count", 0)),
        top_section=top_section,
    )


@router.message(Command("today"))
async def handle_owner_today(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Return live daily store summary strictly to OWNER_TELEGRAM_IDS."""
    await state.clear()
    user = message.from_user
    user_id = user.id if user else None
    lang = get_user_lang(user_id, settings.default_lang)

    if not is_owner(user_id, settings):
        await message.answer(t("owner_unauthorized", lang))
        return

    try:
        data = await api_client.get_owner_today(telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch /today report: %s", exc)
        await message.answer(t("api_error", lang))
        return

    await message.answer(format_today_report(data, lang))


def format_shift_report(data: dict[str, Any], lang: str = "uz") -> str:
    open_shifts = data.get("open_shifts") or []
    closed_today = data.get("closed_today") or []
    header = "🧾 <b>Faol kassa smenalari</b>" if lang == "uz" else "🧾 <b>Активные кассовые смены</b>"
    lines = [header]
    if not open_shifts:
        lines.append("Hozir ochiq smena yo'q." if lang == "uz" else "Открытых смен сейчас нет.")
    for s in open_shifts:
        cashier = escape_html(s.get("cashier_name") or "—")
        lines.append(
            f"• <b>#{s.get('id')}</b> {cashier}\n"
            f"  Kutilgan naqd: <b>{format_som(s.get('expected_cash', 0))}</b> | "
            f"Karta: {format_som(s.get('card_sales_total', 0))} | "
            f"Nasiya: {format_som(s.get('nasiya_sales_total', 0))}"
        )
    if closed_today:
        sub = "\n<b>Bugun yopilgan smenalar:</b>" if lang == "uz" else "\n<b>Закрытые сегодня:</b>"
        lines.append(sub)
        for s in closed_today[:5]:
            disc = int(s.get("discrepancy", 0))
            mark = "✅" if disc == 0 else "⚠️"
            lines.append(
                f"{mark} #{s.get('id')} {escape_html(s.get('cashier_name') or '—')} — "
                f"Farq: <b>{format_som(disc)}</b>"
            )
    return "\n".join(lines)


def format_nasiya_report(data: dict[str, Any], lang: str = "uz") -> str:
    total = format_som(data.get("total_active_debt", 0))
    overdue = data.get("overdue") or []
    due_soon = data.get("due_soon") or []
    if lang == "ru":
        lines = [
            "📒 <b>Отчёт по насие</b>",
            f"Общий активный долг: <b>{total}</b>",
            f"Просрочено: <b>{len(overdue)}</b> | Скоро срок: <b>{len(due_soon)}</b>",
        ]
    else:
        lines = [
            "📒 <b>Nasiya hisoboti</b>",
            f"Jami aktiv qarz: <b>{total}</b>",
            f"Muddati o'tgan: <b>{len(overdue)}</b> | Tez orada: <b>{len(due_soon)}</b>",
        ]
    for acc in (overdue + due_soon)[:8]:
        badge = "🔴" if acc.get("status") == "overdue" else "🟡"
        lines.append(
            f"{badge} {escape_html(acc.get('customer_name') or '—')} ({escape_html(acc.get('phone') or '—')}) — "
            f"<b>{format_som(acc.get('balance', 0))}</b> ({escape_html(acc.get('next_due_date') or '—')})"
        )
    return "\n".join(lines)


def format_profit_report(data: dict[str, Any], lang: str = "uz") -> str:
    s = data.get("summary") or data
    rev = format_som(s.get("total_revenue", s.get("revenue", 0)))
    pos_rev = format_som(s.get("pos_revenue", 0))
    cc_rev = format_som(s.get("click_collect_revenue", 0))
    cogs = format_som(s.get("cogs", 0))
    profit = format_som(s.get("gross_profit", 0))
    margin = s.get("margin_percent", 0)
    disc = format_som(s.get("shift_discrepancy_net", 0))
    refunds = int(s.get("refunds_count", 0))
    if lang == "ru":
        return "\n".join([
            f"📊 <b>Прибыль за сегодня ({escape_html(data.get('start_date') or '—')})</b>",
            f"Выручка: <b>{rev}</b>",
            f"  • POS: {pos_rev} | C&C: {cc_rev}",
            f"Себестоимость (COGS): {cogs}",
            f"Валовая прибыль: <b>{profit}</b> ({margin}%)",
            f"Возвраты/отмены: {refunds} | Расхождения кассы: {disc}",
        ])
    return "\n".join([
        f"📊 <b>Bugungi foyda ({escape_html(data.get('start_date') or '—')})</b>",
        f"Tushum: <b>{rev}</b>",
        f"  • POS: {pos_rev} | C&C: {cc_rev}",
        f"Tannarx (COGS): {cogs}",
        f"Yalpi foyda: <b>{profit}</b> ({margin}%)",
        f"Qaytarish/bekor: {refunds} ta | Kassa farqi: {disc}",
    ])


@router.message(Command("shift"))
async def handle_owner_shift(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    if not is_owner(user_id, settings):
        await message.answer(t("owner_unauthorized", lang))
        return
    try:
        data = await api_client.get_owner_shift(telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch /shift report: %s", exc)
        await message.answer(t("api_error", lang))
        return
    await message.answer(format_shift_report(data, lang))


@router.message(Command("nasiya"))
async def handle_owner_nasiya(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    if not is_owner(user_id, settings):
        await message.answer(t("owner_unauthorized", lang))
        return
    try:
        data = await api_client.get_owner_nasiya(telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch /nasiya report: %s", exc)
        await message.answer(t("api_error", lang))
        return
    await message.answer(format_nasiya_report(data, lang))


@router.message(Command("profit"))
async def handle_owner_profit(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    if not is_owner(user_id, settings):
        await message.answer(t("owner_unauthorized", lang))
        return
    try:
        data = await api_client.get_owner_profit(telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch /profit report: %s", exc)
        await message.answer(t("api_error", lang))
        return
    await message.answer(format_profit_report(data, lang))
