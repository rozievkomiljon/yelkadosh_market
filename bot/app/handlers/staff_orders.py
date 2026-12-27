"""Staff group inline order picking & cancellation workflow handlers."""

from __future__ import annotations

import logging
import re
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.api_client import (
    ConflictAPIError,
    DjangoInternalClient,
    InternalAPIError,
    NotFoundAPIError,
)
from app.config import Settings
from app.i18n import (
    CANCEL_REASONS,
    cancel_reason_label,
    escape_html,
    get_user_lang,
    status_label,
    t,
)
from app.keyboards.staff import cancel_reason_keyboard, order_action_keyboard
from app.middlewares.auth import is_staff_context

logger = logging.getLogger(__name__)
router = Router(name="staff_orders")

STATUS_LINE_RE = re.compile(r"^(Holati|Статус):\s*.*$", re.MULTILINE)
VALID_TRANSITION_TARGETS = frozenset({"preparing", "ready", "completed"})


class CancelOrderStates(StatesGroup):
    waiting_reason = State()


def _actor_name(user: Any) -> str:
    if user is None:
        return "Staff"
    name = getattr(user, "full_name", None) or getattr(user, "username", None) or "Staff"
    return str(name)


def update_card_status_text(
    original_text: str | None,
    order_code: str,
    new_status: str,
    *,
    actor_name: str | None = None,
    reason: str | None = None,
    lang: str = "uz",
) -> str:
    """Update the status line (and optional actor/reason) on a staff picking card."""
    label = status_label(new_status, lang)
    prefix = "Holati" if lang == "uz" else "Статус"
    new_status_line = f"{prefix}: <b>{escape_html(label)}</b>"

    base = (original_text or "").strip()
    if not base:
        base = f"🧾 Buyurtma <code>{escape_html(order_code)}</code>\n{new_status_line}"
    elif STATUS_LINE_RE.search(base):
        base = STATUS_LINE_RE.sub(new_status_line, base, count=1)
    else:
        base = f"{base}\n{new_status_line}"

    extras: list[str] = []
    if reason:
        r_label = "Sabab" if lang == "uz" else "Причина"
        extras.append(f"{r_label}: {escape_html(reason)}")
    if actor_name:
        a_label = "Xodim" if lang == "uz" else "Сотрудник"
        extras.append(f"{a_label}: {escape_html(actor_name)}")

    if extras:
        base = f"{base}\n" + "\n".join(extras)
    return base


async def _safe_edit_card(
    message: Any,
    text: str,
    reply_markup: Any,
) -> None:
    """Edit message text and markup, ignoring benign 'message is not modified' errors."""
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        logger.warning("Failed to edit staff order card: %s", exc)


@router.callback_query(F.data.startswith("ord:"))
async def handle_staff_order_callback(
    callback: CallbackQuery,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Process staff picking card callbacks with strict role gating."""
    user = callback.from_user
    chat_id = callback.message.chat.id if callback.message and callback.message.chat else None
    lang = get_user_lang(user.id if user else None, settings.default_lang)

    if not is_staff_context(chat_id, user.id if user else None, settings):
        await callback.answer(t("staff_unauthorized", lang), show_alert=True)
        return

    parts = (callback.data or "").split(":")
    if len(parts) < 3:
        await callback.answer("Noto'g'ri tugma", show_alert=True)
        return

    action = parts[1].strip().lower()
    order_code = parts[2].strip()
    actor = _actor_name(user)

    if action == "cancel_menu":
        current_status = "reserved"
        if callback.message and getattr(callback.message, "reply_markup", None):
            markup = callback.message.reply_markup
            for row in markup.inline_keyboard:
                for btn in row:
                    cb = btn.callback_data or ""
                    if cb.startswith("ord:ready:"):
                        current_status = "preparing"
                    elif cb.startswith("ord:completed:"):
                        current_status = "ready"
                    elif cb.startswith("ord:preparing:"):
                        current_status = "reserved"
        await callback.answer()
        if callback.message:
            try:
                await callback.message.edit_reply_markup(
                    reply_markup=cancel_reason_keyboard(
                        order_code, lang=lang, current_status=current_status
                    )
                )
            except TelegramBadRequest:
                await callback.message.answer(
                    t("staff_cancel_menu", lang, order_code=escape_html(order_code)),
                    reply_markup=cancel_reason_keyboard(
                        order_code, lang=lang, current_status=current_status
                    ),
                )
        return

    if action == "cancel_back":
        prev_status = parts[3].strip().lower() if len(parts) >= 4 else "reserved"
        await callback.answer()
        if callback.message:
            try:
                await callback.message.edit_reply_markup(
                    reply_markup=order_action_keyboard(order_code, prev_status, lang=lang)
                )
            except TelegramBadRequest:
                pass
        return

    if action == "cancel":
        reason_code = parts[3].strip().lower() if len(parts) >= 4 else "custom"
        if reason_code == "custom":
            await state.set_state(CancelOrderStates.waiting_reason)
            await state.update_data(
                order_code=order_code,
                card_chat_id=chat_id,
                card_message_id=callback.message.message_id if callback.message else None,
                card_text=callback.message.text if callback.message else None,
            )
            await callback.answer()
            if callback.message:
                await callback.message.answer(
                    t("staff_custom_reason_prompt", lang, order_code=escape_html(order_code))
                )
            return

        if reason_code not in CANCEL_REASONS:
            reason_text = reason_code
        else:
            reason_text = cancel_reason_label(reason_code, lang)

        await _perform_transition(
            callback=callback,
            order_code=order_code,
            target_status="cancelled",
            actor=actor,
            reason=reason_text,
            api_client=api_client,
            lang=lang,
        )
        return

    if action in VALID_TRANSITION_TARGETS:
        await _perform_transition(
            callback=callback,
            order_code=order_code,
            target_status=action,
            actor=actor,
            reason=None,
            api_client=api_client,
            lang=lang,
        )
        return

    await callback.answer("Noma'lum amal", show_alert=True)


async def _perform_transition(
    *,
    callback: CallbackQuery,
    order_code: str,
    target_status: str,
    actor: str,
    reason: str | None,
    api_client: DjangoInternalClient,
    lang: str,
) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    try:
        updated = await api_client.transition_order(
            order_code=order_code,
            target_status=target_status,
            reason=reason,
            actor_name=actor,
            telegram_user_id=user_id,
        )
    except ConflictAPIError as exc:
        await callback.answer(
            t("staff_stale_toast", lang, detail=exc.detail[:140]),
            show_alert=True,
        )
        return
    except NotFoundAPIError as exc:
        await callback.answer(
            t("staff_stale_toast", lang, detail=exc.detail[:140]),
            show_alert=True,
        )
        return
    except InternalAPIError as exc:
        logger.warning("Order transition failed for %s -> %s: %s", order_code, target_status, exc)
        await callback.answer(t("api_error", lang), show_alert=True)
        return

    new_status = str(updated.get("status") or target_status).strip().lower()
    resolved_code = str(updated.get("order_code") or updated.get("code") or order_code)
    new_markup = order_action_keyboard(resolved_code, new_status, lang=lang)

    if callback.message:
        original_text = getattr(callback.message, "html_text", None) or callback.message.text
        updated_text = update_card_status_text(
            original_text,
            resolved_code,
            new_status,
            actor_name=actor,
            reason=reason or updated.get("cancel_reason"),
            lang=lang,
        )
        await _safe_edit_card(callback.message, updated_text, new_markup)

    await callback.answer(
        t(
            "staff_updated_toast",
            lang,
            order_code=resolved_code,
            status_label=status_label(new_status, lang),
        )
    )


@router.message(CancelOrderStates.waiting_reason, F.text)
async def handle_custom_cancel_reason(
    message: Message,
    state: FSMContext,
    bot: Bot,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Handle custom cancellation reason entered by authorized staff."""
    user = message.from_user
    chat_id = message.chat.id if message.chat else None
    lang = get_user_lang(user.id if user else None, settings.default_lang)

    if not is_staff_context(chat_id, user.id if user else None, settings):
        await state.clear()
        await message.answer(t("staff_unauthorized", lang))
        return

    text = (message.text or "").strip()
    if text.startswith("/cancel"):
        await state.clear()
        await message.answer(t("staff_custom_reason_cancelled", lang))
        return

    fsm_data = await state.get_data()
    order_code = str(fsm_data.get("order_code") or "")
    card_chat_id = fsm_data.get("card_chat_id")
    card_message_id = fsm_data.get("card_message_id")
    card_text = fsm_data.get("card_text")
    await state.clear()

    if not order_code:
        await message.answer(t("api_error", lang))
        return

    actor = _actor_name(user)
    try:
        updated = await api_client.transition_order(
            order_code=order_code,
            target_status="cancelled",
            reason=text,
            actor_name=actor,
            telegram_user_id=user.id if user else None,
        )
    except (ConflictAPIError, NotFoundAPIError) as exc:
        await message.answer(t("staff_stale_toast", lang, detail=escape_html(exc.detail)))
        return
    except InternalAPIError as exc:
        logger.warning("Custom cancel failed for %s: %s", order_code, exc)
        await message.answer(t("api_error", lang))
        return

    new_status = str(updated.get("status") or "cancelled").strip().lower()
    if card_chat_id and card_message_id:
        updated_text = update_card_status_text(
            card_text,
            order_code,
            new_status,
            actor_name=actor,
            reason=text,
            lang=lang,
        )
        try:
            await bot.edit_message_text(
                chat_id=card_chat_id,
                message_id=card_message_id,
                text=updated_text,
                reply_markup=order_action_keyboard(order_code, new_status, lang=lang),
            )
        except TelegramBadRequest:
            pass

    await message.answer(
        t(
            "staff_custom_done",
            lang,
            order_code=escape_html(order_code),
            reason=escape_html(text),
        )
    )
