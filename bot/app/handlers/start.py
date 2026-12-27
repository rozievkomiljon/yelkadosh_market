"""Start, deep-link order tracking, phone linking, help, and language handlers."""

from __future__ import annotations

import logging
import re

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import (
    escape_html,
    format_som,
    get_user_lang,
    set_user_lang,
    status_label,
    t,
)
from app.keyboards.customer import (
    language_inline_keyboard,
    main_menu_keyboard,
    order_link_keyboard,
)

logger = logging.getLogger(__name__)
router = Router(name="start")

ORDER_DEEPLINK_RE = re.compile(r"^order_([A-Za-z0-9\-_]+)$", re.IGNORECASE)
HELP_BUTTON_TEXTS = {t("btn_help", "uz"), t("btn_help", "ru")}


def parse_order_deeplink(arg: str | None) -> str | None:
    """Parse deep-link arg like `order_YM-104` into `YM-104`."""
    if not arg:
        return None
    match = ORDER_DEEPLINK_RE.match(arg.strip())
    if not match:
        return None
    return match.group(1).upper()


@router.message(CommandStart())
async def handle_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Handle `/start` and deep-link `/start order_YM-104`."""
    await state.clear()
    user = message.from_user
    if user is None:
        return

    lang = get_user_lang(user.id, settings.default_lang)
    order_code = parse_order_deeplink(command.args)
    display_name = escape_html(user.full_name or user.username or "Mehmon")

    link_data: dict | None = None
    link_failed = False
    try:
        link_data = await api_client.link_telegram(
            telegram_id=user.id,
            telegram_username=user.username,
            order_code=order_code,
        )
    except InternalAPIError as exc:
        logger.warning("Failed to link telegram user=%s order=%s: %s", user.id, order_code, exc)
        link_failed = True

    await message.answer(
        t("welcome", lang, name=display_name),
        reply_markup=main_menu_keyboard(lang),
    )

    if not order_code:
        return

    if link_failed or not link_data or not link_data.get("linked"):
        await message.answer(
            t("order_link_not_found", lang, order_code=escape_html(order_code)),
        )
        return

    resolved_code = str(link_data.get("order_code") or order_code)
    raw_status = str(link_data.get("status") or "reserved")
    resolved_status = (
        str(link_data["status_label_uz"])
        if lang == "uz" and link_data.get("status_label_uz")
        else status_label(raw_status, lang)
    )
    total_str = format_som(link_data.get("total", 0))
    cashback_bal = link_data.get("cashback_balance")
    cashback_line = (
        t("cashback_balance_inline", lang, balance=format_som(cashback_bal))
        if cashback_bal is not None
        else ""
    )

    await message.answer(
        t(
            "order_linked_card",
            lang,
            order_code=escape_html(resolved_code),
            status_label=escape_html(resolved_status),
            total=total_str,
            cashback_line=cashback_line,
        ),
        reply_markup=order_link_keyboard(resolved_code, settings.site_url, lang),
    )


@router.message(Command("help"))
@router.message(F.text.in_(HELP_BUTTON_TEXTS))
async def handle_help(
    message: Message,
    state: FSMContext,
    settings: Settings,
) -> None:
    """Show store contact info, working hours, and language toggle."""
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    await message.answer(
        t(
            "help_text",
            lang,
            address=escape_html(settings.store_address),
            hours=escape_html(settings.store_hours),
            phone=escape_html(settings.store_phone),
            instagram=escape_html(settings.store_instagram),
        ),
        reply_markup=language_inline_keyboard(lang),
    )


@router.message(Command("lang"))
async def handle_lang_command(message: Message, settings: Settings) -> None:
    """Prompt user to pick UZ or RU language."""
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    await message.answer(
        t("lang_prompt", lang),
        reply_markup=language_inline_keyboard(lang),
    )


@router.callback_query(F.data.startswith("lang:"))
async def handle_lang_callback(callback: CallbackQuery) -> None:
    """Switch active language for the user and refresh reply keyboard."""
    user = callback.from_user
    raw_lang = (callback.data or "").split(":", 1)[1] if ":" in (callback.data or "") else "uz"
    new_lang = set_user_lang(user.id, raw_lang)
    await callback.answer(t("lang_updated", new_lang))
    if callback.message:
        try:
            await callback.message.edit_reply_markup(
                reply_markup=language_inline_keyboard(new_lang)
            )
        except Exception:
            pass
        await callback.message.answer(
            t("lang_updated", new_lang),
            reply_markup=main_menu_keyboard(new_lang),
        )


@router.message(F.contact)
async def handle_contact_link(
    message: Message,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Link customer's own shared Telegram phone number."""
    user = message.from_user
    contact = message.contact
    if user is None or contact is None:
        return
    lang = get_user_lang(user.id, settings.default_lang)
    if contact.user_id is not None and contact.user_id != user.id:
        await message.answer(t("phone_link_owner_mismatch", lang))
        return
    try:
        data = await api_client.link_telegram(
            telegram_id=user.id,
            telegram_username=user.username,
            phone=contact.phone_number,
        )
    except InternalAPIError as exc:
        logger.warning("Failed to link phone for user=%s: %s", user.id, exc)
        await message.answer(t("api_error", lang))
        return
    balance = format_som(data.get("cashback_balance", 0))
    await message.answer(t("phone_linked_ok", lang, balance=balance))
