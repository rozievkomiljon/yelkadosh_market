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
