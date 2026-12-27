"""Tests for i18n helpers, currency formatting, config parsing, and keyboards."""

from __future__ import annotations

from decimal import Decimal

from app.config import Settings
from app.i18n import (
    cancel_reason_label,
    format_som,
    get_user_lang,
    set_user_lang,
    status_label,
    t,
)
from app.keyboards.customer import (
    DEALS_CALLBACK_SLUG,
    categories_inline_keyboard,
    language_inline_keyboard,
    main_menu_keyboard,
)
from app.keyboards.staff import cancel_reason_keyboard, order_action_keyboard


def test_format_som() -> None:
    assert format_som(14000) == "14 000 so'm"
    assert format_som(0) == "0 so'm"
    assert format_som(Decimal("1250000.00")) == "1 250 000 so'm"
    assert format_som(-5500) == "-5 500 so'm"
    assert format_som("7500") == "7 500 so'm"
    assert format_som(None) == "0 so'm"


def test_i18n_uz_default_and_ru_switch() -> None:
    assert get_user_lang(999) == "uz"
    assert status_label("ready", "uz") == "Olib ketishga tayyor"
    assert status_label("ready", "ru") == "Готов к выдаче"
    assert cancel_reason_label("out_of_stock", "uz") == "Mahsulot tugagan"
    assert cancel_reason_label("out_of_stock", "ru") == "Нет в наличии"

    set_user_lang(999, "ru")
    assert get_user_lang(999) == "ru"
    assert "Каталог" in t("btn_catalog", get_user_lang(999))


def test_settings_parses_owner_ids() -> None:
    s1 = Settings(OWNER_TELEGRAM_IDS="")
    assert s1.owner_telegram_ids == []

    s2 = Settings(OWNER_TELEGRAM_IDS="101, 202,303")
    assert s2.owner_telegram_ids == [101, 202, 303]

    s3 = Settings(OWNER_TELEGRAM_IDS="[11, 22]")
    assert s3.owner_telegram_ids == [11, 22]

    s4 = Settings(STAFF_GROUP_CHAT_ID="")
    assert s4.staff_group_chat_id == 0


def test_customer_keyboards() -> None:
    kb = main_menu_keyboard("uz")
    texts = [btn.text for row in kb.keyboard for btn in row]
    assert any("Katalog" in txt for txt in texts)
    assert any("Aksiyalar" in txt for txt in texts)
    assert any("Qidiruv" in txt for txt in texts)
    assert any("Keshbek" in txt for txt in texts)
    assert any("Yordam" in txt for txt in texts)

    cats = categories_inline_keyboard(
        [
            {"slug": "dairy", "name_uz": "Sut mahsulotlari", "name_ru": "Молочное"},
            {"slug": "bakery", "name_uz": "Non", "name_ru": "Хлеб"},
        ],
        lang="uz",
    )
    callbacks = [btn.callback_data for row in cats.inline_keyboard for btn in row]
    assert f"cat:{DEALS_CALLBACK_SLUG}" in callbacks
    assert "cat:dairy" in callbacks
    assert "cat:bakery" in callbacks

    lang_kb = language_inline_keyboard("ru")
    lang_cbs = [btn.callback_data for row in lang_kb.inline_keyboard for btn in row]
    assert lang_cbs == ["lang:uz", "lang:ru"]


def test_staff_order_keyboards_match_status_transitions() -> None:
    reserved_kb = order_action_keyboard("YM-104", "reserved", lang="uz")
    assert reserved_kb is not None
    cbs = [b.callback_data for row in reserved_kb.inline_keyboard for b in row]
    assert cbs == ["ord:preparing:YM-104", "ord:cancel_menu:YM-104"]

    preparing_kb = order_action_keyboard("YM-104", "preparing", lang="uz")
    assert preparing_kb is not None
    cbs = [b.callback_data for row in preparing_kb.inline_keyboard for b in row]
    assert cbs == ["ord:ready:YM-104", "ord:cancel_menu:YM-104"]

    ready_kb = order_action_keyboard("YM-104", "ready", lang="uz")
    assert ready_kb is not None
    cbs = [b.callback_data for row in ready_kb.inline_keyboard for b in row]
    assert cbs == ["ord:completed:YM-104", "ord:cancel_menu:YM-104"]

    assert order_action_keyboard("YM-104", "completed") is None
    assert order_action_keyboard("YM-104", "cancelled") is None
    assert order_action_keyboard("YM-104", "expired") is None

    cancel_kb = cancel_reason_keyboard("YM-104", lang="uz", current_status="preparing")
    cancel_cbs = [b.callback_data for row in cancel_kb.inline_keyboard for b in row]
    assert "ord:cancel:YM-104:out_of_stock" in cancel_cbs
    assert "ord:cancel:YM-104:custom" in cancel_cbs
    assert "ord:cancel_back:YM-104:preparing" in cancel_cbs
