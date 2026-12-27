"""Customer catalog browsing, hot deals, and quick text search handlers."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import escape_html, format_som, get_user_lang, t
from app.keyboards.customer import DEALS_CALLBACK_SLUG, categories_inline_keyboard

logger = logging.getLogger(__name__)
router = Router(name="catalog")

CATALOG_BUTTON_TEXTS = {t("btn_catalog", "uz"), t("btn_catalog", "ru")}
DEALS_BUTTON_TEXTS = {t("btn_deals", "uz"), t("btn_deals", "ru")}
SEARCH_BUTTON_TEXTS = {t("btn_search", "uz"), t("btn_search", "ru")}


class SearchStates(StatesGroup):
    waiting_query = State()


def format_product_line(product: dict[str, Any], lang: str = "uz") -> str:
    """Format a single product entry with price, discount, and stock."""
    if lang == "ru":
        name = product.get("name_ru") or product.get("name") or product.get("name_uz") or "—"
    else:
        name = product.get("name_uz") or product.get("name") or product.get("name_ru") or "—"
    price = product.get("price") or product.get("sale_price") or 0
    old_price = product.get("old_price") or product.get("original_price")
    discount_pct = product.get("discount_percent")
    unit = product.get("unit") or ""
    stock = product.get("stock")
    if stock is None:
        stock = product.get("stock_qty")

    price_text = f"<b>{format_som(price)}</b>"
    if old_price and str(old_price) != str(price):
        badge = f" (-{int(discount_pct)}%)" if discount_pct else ""
        price_text = f"<s>{format_som(old_price)}</s> → {price_text}{badge}"
    if unit:
        price_text += f" / {escape_html(unit)}"

    stock_line = ""
    if stock is not None:
        try:
            qty = float(stock)
            if qty <= 0:
                stock_line = f" · <i>{t('stock_out', lang)}</i>"
            else:
                qty_disp = int(qty) if qty.is_integer() else qty
                stock_line = f" · <i>{t('stock_in', lang, qty=qty_disp)}</i>"
        except (TypeError, ValueError):
            pass

    return f"• <b>{escape_html(name)}</b>\n  {price_text}{stock_line}"


def format_product_list(
    products: list[dict[str, Any]],
    header: str,
    empty_text: str,
    lang: str = "uz",
    limit: int = 15,
) -> str:
    """Build a Telegram HTML message displaying a list of products."""
    if not products:
        return empty_text
    lines = [header]
    for item in products[:limit]:
        lines.append(format_product_line(item, lang))
    return "\n".join(lines)


@router.message(Command("catalog"))
@router.message(F.text.in_(CATALOG_BUTTON_TEXTS))
async def handle_catalog_menu(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Show catalog categories as inline buttons."""
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    try:
        data = await api_client.get_catalog(telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch catalog: %s", exc)
        await message.answer(t("api_error", lang))
        return

    categories = data.get("categories") or []
    if not categories:
        products = data.get("products") or []
        await message.answer(
            format_product_list(
                products,
                header=t("catalog_choose_category", lang),
                empty_text=t("catalog_empty", lang),
                lang=lang,
            )
        )
        return

    await message.answer(
        t("catalog_choose_category", lang),
        reply_markup=categories_inline_keyboard(categories, lang),
    )


@router.message(Command("deals"))
@router.message(F.text.in_(DEALS_BUTTON_TEXTS))
async def handle_deals(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Display hot deals / quick-sale products."""
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    try:
        data = await api_client.get_catalog(deals=True, telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Failed to fetch deals: %s", exc)
        await message.answer(t("api_error", lang))
        return

    products = data.get("products") or []
    await message.answer(
        format_product_list(
            products,
            header=t("deals_header", lang),
            empty_text=t("deals_empty", lang),
            lang=lang,
        )
    )


@router.callback_query(F.data.startswith("cat:"))
async def handle_category_callback(
    callback: CallbackQuery,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Filter catalog products by selected category or quick deals."""
    user_id = callback.from_user.id
    lang = get_user_lang(user_id, settings.default_lang)
    slug = (callback.data or "").split(":", 1)[1] if ":" in (callback.data or "") else ""
    is_deals = slug == DEALS_CALLBACK_SLUG

    try:
        data = await api_client.get_catalog(
            category=None if is_deals else slug,
            deals=is_deals,
            telegram_user_id=user_id,
        )
    except InternalAPIError as exc:
        logger.warning("Failed to fetch category=%s: %s", slug, exc)
        await callback.answer(t("api_error", lang), show_alert=True)
        return

    products = data.get("products") or []
    categories = data.get("categories") or []
    if is_deals:
        header = t("deals_header", lang)
        empty = t("deals_empty", lang)
    else:
        cat_label = slug
        for cat in categories:
            if str(cat.get("slug") or cat.get("id")) == slug:
                cat_label = str(
                    cat.get("name_ru") if lang == "ru" else cat.get("name_uz")
                ) or str(cat.get("name") or slug)
                break
        header = f"🛍 <b>{escape_html(cat_label)}</b>\n"
        empty = t("catalog_empty", lang)

    text = format_product_list(products, header=header, empty_text=empty, lang=lang)
    markup = categories_inline_keyboard(categories, lang) if categories else None
    await callback.answer()
    if callback.message:
        try:
            await callback.message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest:
            await callback.message.answer(text, reply_markup=markup)


async def _run_search(
    message: Message,
    query: str,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    cleaned = query.strip()
    if len(cleaned) < 2:
        await message.answer(t("search_too_short", lang))
        return
    try:
        data = await api_client.get_catalog(search=cleaned, telegram_user_id=user_id)
    except InternalAPIError as exc:
        logger.warning("Search failed for query=%s: %s", cleaned, exc)
        await message.answer(t("api_error", lang))
        return

    products = data.get("products") or []
    safe_q = escape_html(cleaned)
    await message.answer(
        format_product_list(
            products,
            header=t("search_header", lang, query=safe_q),
            empty_text=t("search_empty", lang, query=safe_q),
            lang=lang,
        )
    )


@router.message(Command("search"))
async def handle_search_command(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Handle `/search <query>` or enter search prompt state."""
    if command.args and command.args.strip():
        await state.clear()
        await _run_search(message, command.args, api_client, settings)
        return
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    await state.set_state(SearchStates.waiting_query)
    await message.answer(t("search_prompt", lang))


@router.message(F.text.in_(SEARCH_BUTTON_TEXTS))
async def handle_search_button(
    message: Message,
    state: FSMContext,
    settings: Settings,
) -> None:
    """Enter search query FSM state when customer taps the Qidiruv button."""
    user_id = message.from_user.id if message.from_user else None
    lang = get_user_lang(user_id, settings.default_lang)
    await state.set_state(SearchStates.waiting_query)
    await message.answer(t("search_prompt", lang))


@router.message(SearchStates.waiting_query, F.text)
async def handle_search_query_input(
    message: Message,
    state: FSMContext,
    api_client: DjangoInternalClient,
    settings: Settings,
) -> None:
    """Execute search query entered while in SearchStates.waiting_query."""
    text = (message.text or "").strip()
    if text.startswith("/cancel"):
        await state.clear()
        return
    await state.clear()
    await _run_search(message, text, api_client, settings)
