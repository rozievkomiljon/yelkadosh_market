"""Customer cashback balance and recent transactions handler."""

from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation
from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import escape_html, format_som, get_user_lang, t

logger = logging.getLogger(__name__)
router = Router(name="cashback")

CASHBACK_BUTTON_TEXTS = {t("btn_cashback", "uz"), t("btn_cashback", "ru")}


def _format_transaction(tx: dict[str, Any]) -> str:
    raw_amount = tx.get("amount", 0)
    try:
        num = Decimal(str(raw_amount))
        prefix = "+" if num > 0 else ""
    except (InvalidOperation, ValueError):
        prefix = ""
    amount_str = f"{prefix}{format_som(raw_amount)}"
    reason = tx.get("description") or tx.get("reason") or tx.get("tx_type") or tx.get("type") or ""
    date_raw = str(tx.get("created_at") or tx.get("date") or "")
    date_short = date_raw[:10] if len(date_raw) >= 10 else date_raw
    meta = " · ".join(part for part in (escape_html(reason), escape_html(date_short)) if part)
    return f"• <b>{amount_str}</b>" + (f" — {meta}" if meta else "")


@router.message(Command("cashback"))
@router.message(F.text.in_(CASHBACK_BUTTON_TEXTS))
async def handle_cashback(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Display customer cashback balance and recent ledger entries."""
    await state.clear()
    user = message.from_user
    if user is None:
        return
    lang = get_user_lang(user.id, settings.default_lang)

    try:
        data = await api_client.get_cashback(telegram_id=user.id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch cashback for user=%s: %s", user.id, exc)
        await message.answer(t("api_error", lang))
        return

    if not data.get("linked"):
        await message.answer(t("cashback_not_linked", lang))
        return

    full_name = escape_html(data.get("full_name") or user.full_name or "—")
    balance = format_som(data.get("balance", 0))
    text = t("cashback_summary", lang, name=full_name, balance=balance)

    transactions = data.get("transactions") or []
    if transactions:
        text += t("cashback_recent_header", lang) + "\n"
        text += "\n".join(_format_transaction(tx) for tx in transactions[:10])
    else:
        text += t("cashback_no_tx", lang)

    await message.answer(text)
