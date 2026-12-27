"""Staff picking card and cancel reason inline keyboards."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.i18n import CANCEL_REASONS, DEFAULT_LANG, cancel_reason_label, normalize_lang, t

TERMINAL_STATUSES = frozenset({"completed", "cancelled", "canceled", "expired"})


def order_action_keyboard(
    order_code: str,
    status: str,
    lang: str = DEFAULT_LANG,
) -> InlineKeyboardMarkup | None:
    """Return inline keyboard matching the order's current picking status.

    Transitions:
    - reserved / new / pending / confirmed -> [Yig'ishni boshlash] | [Bekor qilish]
    - preparing -> [Tayyor deb belgilash] | [Bekor qilish]
    - ready -> [Topshirildi] | [Bekor qilish]
    - completed / cancelled / expired -> None
    """
    loc = normalize_lang(lang)
    code = order_code.strip()
    norm_status = (status or "new").strip().lower()

    if norm_status in TERMINAL_STATUSES:
        return None

    cancel_btn = InlineKeyboardButton(
        text=f"❌ {t('btn_staff_cancel', loc)}",
        callback_data=f"ord:cancel_menu:{code}",
    )

    if norm_status == "preparing":
        primary_btn = InlineKeyboardButton(
            text=f"✅ {t('btn_staff_ready', loc)}",
            callback_data=f"ord:ready:{code}",
        )
    elif norm_status == "ready":
        primary_btn = InlineKeyboardButton(
            text=f"🤝 {t('btn_staff_complete', loc)}",
            callback_data=f"ord:completed:{code}",
        )
    else:
        primary_btn = InlineKeyboardButton(
            text=f"📦 {t('btn_staff_prepare', loc)}",
            callback_data=f"ord:preparing:{code}",
        )

    return InlineKeyboardMarkup(inline_keyboard=[[primary_btn], [cancel_btn]])


def cancel_reason_keyboard(
    order_code: str,
    lang: str = DEFAULT_LANG,
    current_status: str = "reserved",
) -> InlineKeyboardMarkup:
    """Build inline cancel reason selector for staff order cancellation."""
    loc = normalize_lang(lang)
    code = order_code.strip()
    rows: list[list[InlineKeyboardButton]] = []
    for reason_code in CANCEL_REASONS:
        rows.append(
            [
                InlineKeyboardButton(
                    text=cancel_reason_label(reason_code, loc),
                    callback_data=f"ord:cancel:{code}:{reason_code}",
                )
            ]
        )
    safe_status = (current_status or "reserved").strip().lower()
    rows.append(
        [
            InlineKeyboardButton(
                text=t("btn_staff_back", loc),
                callback_data=f"ord:cancel_back:{code}:{safe_status}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
