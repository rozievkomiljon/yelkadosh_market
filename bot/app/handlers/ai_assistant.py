"""Optional natural-language AI sales handler with order confirmation guard."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.ai_sales import run_ai_sales_turn
from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import escape_html, format_som, get_user_lang

logger = logging.getLogger(__name__)
router = Router(name="ai_assistant")

# Lightweight in-memory pending drafts keyed by draft token.
_PENDING_DRAFTS: dict[str, dict[str, Any]] = {}


def _confirm_keyboard(token: str, lang: str) -> InlineKeyboardMarkup:
    yes_txt = "✅ Tasdiqlash" if lang == "uz" else "✅ Подтвердить"
    no_txt = "❌ Bekor qilish" if lang == "uz" else "❌ Отмена"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=yes_txt, callback_data=f"aidraft:ok:{token}"),
                InlineKeyboardButton(text=no_txt, callback_data=f"aidraft:no:{token}"),
            ]
        ]
    )


@router.message(F.text & ~F.text.startswith("/"))
async def handle_ai_text(
    message: Message,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    if not message.text or message.chat.type != "private":
        return
    user = message.from_user
    user_id = user.id if user else None
    lang = get_user_lang(user_id, settings.default_lang)

    reply = await run_ai_sales_turn(
        message.text,
        api_client,
        settings,
        lang=lang,
        telegram_user_id=user_id,
    )
    markup = None
    if reply.pending_draft:
        token = uuid.uuid4().hex[:10]
        _PENDING_DRAFTS[token] = reply.pending_draft
        markup = _confirm_keyboard(token, lang)
    await message.answer(reply.text, reply_markup=markup)


@router.callback_query(F.data.startswith("aidraft:"))
async def handle_draft_confirmation(
    callback: CallbackQuery,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    parts = (callback.data or "").split(":", 2)
    if len(parts) != 3:
        await callback.answer()
        return
    action, token = parts[1], parts[2]
    draft = _PENDING_DRAFTS.pop(token, None)
    user_id = callback.from_user.id if callback.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)

    if action == "no" or not draft:
        txt = "Buyurtma bekor qilindi." if lang == "uz" else "Заказ отменён."
        await callback.message.edit_text(txt)
        await callback.answer()
        return

    try:
        order = await api_client.create_order_draft(
            items=draft["items"],
            customer_name=draft["customer_name"],
            customer_phone=draft["customer_phone"],
            note=draft.get("note", ""),
            telegram_user_id=user_id,
            idempotency_key=f"tg-draft:{token}",
        )
    except InternalAPIError as exc:
        await callback.message.edit_text(f"⚠️ {escape_html(exc.detail)}")
        await callback.answer()
        return

    code = escape_html(order.get("code") or "—")
    total = format_som(order.get("total", 0))
    ok_txt = (
        f"🎉 Buyurtma yaratildi: <code>{code}</code>\nJami: <b>{total}</b>"
        if lang == "uz"
        else f"🎉 Заказ создан: <code>{code}</code>\nИтого: <b>{total}</b>"
    )
    await callback.message.edit_text(ok_txt)
    await callback.answer()
