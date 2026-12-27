"""Customer reply and inline keyboards."""

from __future__ import annotations

from typing import Any

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.i18n import DEFAULT_LANG, normalize_lang, t

DEALS_CALLBACK_SLUG = "__deals__"


def main_menu_keyboard(lang: str = DEFAULT_LANG) -> ReplyKeyboardMarkup:
    """Build main reply keyboard (Katalog, Aksiyalar, Qidiruv, Keshbek, Yordam)."""
    loc = normalize_lang(lang)
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=t("btn_catalog", loc)),
                KeyboardButton(text=t("btn_deals", loc)),
            ],
            [
                KeyboardButton(text=t("btn_search", loc)),
                KeyboardButton(text=t("btn_cashback", loc)),
            ],
            [
                KeyboardButton(text=t("btn_help", loc)),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder=t("btn_search", loc),
    )


def categories_inline_keyboard(
    categories: list[dict[str, Any]],
    lang: str = DEFAULT_LANG,
) -> InlineKeyboardMarkup:
    """Build inline category selector buttons with a quick-deals shortcut."""
    loc = normalize_lang(lang)
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=t("btn_all_deals", loc),
                callback_data=f"cat:{DEALS_CALLBACK_SLUG}",
            )
        ]
    ]
    current_row: list[InlineKeyboardButton] = []
    for cat in categories:
        slug = str(cat.get("slug") or cat.get("id") or "").strip()
        if not slug:
            continue
        if loc == "ru":
            label = str(cat.get("name_ru") or cat.get("name") or cat.get("name_uz") or slug)
        else:
            label = str(cat.get("name_uz") or cat.get("name") or cat.get("name_ru") or slug)
        current_row.append(
            InlineKeyboardButton(
                text=label[:32],
                callback_data=f"cat:{slug[:55]}",
            )
        )
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def language_inline_keyboard(lang: str = DEFAULT_LANG) -> InlineKeyboardMarkup:
    """Build language toggle inline buttons (UZ / RU)."""
    loc = normalize_lang(lang)
    uz_label = "🇺🇿 O'zbekcha ✓" if loc == "uz" else "🇺🇿 O'zbekcha"
    ru_label = "🇷🇺 Русский ✓" if loc == "ru" else "🇷🇺 Русский"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=uz_label, callback_data="lang:uz"),
                InlineKeyboardButton(text=ru_label, callback_data="lang:ru"),
            ]
        ]
    )


def order_link_keyboard(
    order_code: str,
    site_url: str = "",
    lang: str = DEFAULT_LANG,
) -> InlineKeyboardMarkup | None:
    """Optional inline button opening the order status page on the storefront."""
    clean_url = (site_url or "").strip().rstrip("/")
    if not clean_url or not order_code:
        return None
    if not clean_url.startswith(("https://", "http://")):
        return None
    loc = normalize_lang(lang)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t("btn_open_order", loc),
                    url=f"{clean_url}/orders/{order_code}",
                )
            ]
        ]
    )
