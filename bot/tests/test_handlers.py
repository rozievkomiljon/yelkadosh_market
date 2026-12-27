"""Tests for bot handlers: deep-link start, staff order workflow, cancel reasons, owner /today."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.filters import CommandObject

from app.api_client import ConflictAPIError
from app.handlers.cashback import handle_cashback
from app.handlers.catalog import handle_deals, handle_search_command
from app.handlers.owner import handle_owner_today
from app.handlers.staff_orders import (
    CancelOrderStates,
    handle_custom_cancel_reason,
    handle_staff_order_callback,
)
from app.handlers.start import handle_start, parse_order_deeplink
from app.keyboards.staff import order_action_keyboard


def _make_message(
    *,
    user_id: int = 555001,
    chat_id: int = 555001,
    full_name: str = "Aziz",
    username: str = "aziz",
    text: str = "",
) -> MagicMock:
    msg = MagicMock()
    msg.from_user = SimpleNamespace(id=user_id, full_name=full_name, username=username)
    msg.chat = SimpleNamespace(id=chat_id)
    msg.text = text
    msg.html_text = text
    msg.message_id = 42
    msg.answer = AsyncMock()
    msg.edit_text = AsyncMock()
    msg.edit_reply_markup = AsyncMock()
    return msg


def _make_callback(
    *,
    data: str,
    user_id: int,
    chat_id: int,
    full_name: str = "Staff User",
    text: str = "🆕 Yangi buyurtma: YM-104\nHolati: Band qilingan\nJami: 14 000 so'm",
    reply_markup=None,
) -> MagicMock:
    cb = MagicMock()
    cb.data = data
    cb.from_user = SimpleNamespace(id=user_id, full_name=full_name, username="staff")
    cb.message = _make_message(user_id=user_id, chat_id=chat_id, text=text)
    cb.message.reply_markup = reply_markup or order_action_keyboard("YM-104", "reserved")
    cb.answer = AsyncMock()
    return cb


def test_parse_order_deeplink() -> None:
    assert parse_order_deeplink("order_YM-104") == "YM-104"
    assert parse_order_deeplink("ORDER_ym-205") == "YM-205"
    assert parse_order_deeplink("other_123") is None
    assert parse_order_deeplink(None) is None


@pytest.mark.asyncio
async def test_start_deeplink_links_and_replies_with_order_card(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    mock_api_client.link_telegram.return_value = {
        "linked": True,
        "order_code": "YM-104",
        "user_name": "Aziz",
        "status": "reserved",
        "status_label_uz": "Band qilingan",
        "total": 45000,
        "cashback_balance": 2500,
    }
    msg = _make_message(user_id=555001, full_name="Aziz Karimov", username="azizk")
    cmd = CommandObject(prefix="/", command="start", args="order_YM-104")

    await handle_start(msg, cmd, mock_fsm_state, mock_api_client, settings)

    mock_api_client.link_telegram.assert_awaited_once_with(
        telegram_id=555001,
        telegram_username="azizk",
        order_code="YM-104",
    )
    assert msg.answer.await_count == 2
    card_text = msg.answer.await_args_list[1].args[0]
    assert "YM-104" in card_text
    assert "Band qilingan" in card_text
    assert "45 000 so'm" in card_text
    assert "2 500 so'm" in card_text


@pytest.mark.asyncio
async def test_unauthorized_staff_callback_is_denied(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    cb = _make_callback(
        data="ord:preparing:YM-104",
        user_id=999999,
        chat_id=999999,
    )
    await handle_staff_order_callback(cb, mock_fsm_state, mock_api_client, settings)

    mock_api_client.transition_order.assert_not_awaited()
    cb.answer.assert_awaited_once()
    assert cb.answer.await_args.kwargs.get("show_alert") is True
    assert "Ruxsat" in cb.answer.await_args.args[0]


@pytest.mark.asyncio
async def test_staff_valid_transition_updates_card_and_markup(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    mock_api_client.transition_order.return_value = {
        "order_code": "YM-104",
        "status": "preparing",
    }
    cb = _make_callback(
        data="ord:preparing:YM-104",
        user_id=777001,
        chat_id=settings.staff_group_chat_id,
        full_name="Sardor",
    )

    await handle_staff_order_callback(cb, mock_fsm_state, mock_api_client, settings)

    mock_api_client.transition_order.assert_awaited_once_with(
        order_code="YM-104",
        target_status="preparing",
        reason=None,
        actor_name="Sardor",
        telegram_user_id=777001,
    )
    cb.message.edit_text.assert_awaited_once()
    edited_text = cb.message.edit_text.await_args.args[0]
    edited_markup = cb.message.edit_text.await_args.kwargs["reply_markup"]
    assert "Tayyorlanmoqda" in edited_text
    assert "Sardor" in edited_text
    btn_cbs = [b.callback_data for row in edited_markup.inline_keyboard for b in row]
    assert btn_cbs == ["ord:ready:YM-104", "ord:cancel_menu:YM-104"]


@pytest.mark.asyncio
async def test_staff_stale_click_handled_cleanly(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    mock_api_client.transition_order.side_effect = ConflictAPIError(
        "Order already completed", status_code=409
    )
    cb = _make_callback(
        data="ord:ready:YM-104",
        user_id=111111,  # owner works from any chat
        chat_id=111111,
    )

    await handle_staff_order_callback(cb, mock_fsm_state, mock_api_client, settings)

    cb.answer.assert_awaited_once()
    assert cb.answer.await_args.kwargs.get("show_alert") is True
    assert "Order already completed" in cb.answer.await_args.args[0]
    cb.message.edit_text.assert_not_awaited()


@pytest.mark.asyncio
async def test_staff_cancel_menu_preset_and_custom_reason_flow(
    settings,
    mock_bot,
    mock_api_client,
    mock_fsm_state,
) -> None:
    # Step 1: open cancel menu
    cb_menu = _make_callback(
        data="ord:cancel_menu:YM-104",
        user_id=777001,
        chat_id=settings.staff_group_chat_id,
    )
    await handle_staff_order_callback(cb_menu, mock_fsm_state, mock_api_client, settings)
    cb_menu.message.edit_reply_markup.assert_awaited_once()
    menu_markup = cb_menu.message.edit_reply_markup.await_args.kwargs["reply_markup"]
    menu_cbs = [b.callback_data for row in menu_markup.inline_keyboard for b in row]
    assert "ord:cancel:YM-104:out_of_stock" in menu_cbs
    assert "ord:cancel:YM-104:custom" in menu_cbs

    # Step 2: preset cancel reason transitions immediately and clears keyboard
    mock_api_client.transition_order.return_value = {
        "order_code": "YM-104",
        "status": "cancelled",
        "cancel_reason": "Mahsulot tugagan",
    }
    cb_preset = _make_callback(
        data="ord:cancel:YM-104:out_of_stock",
        user_id=777001,
        chat_id=settings.staff_group_chat_id,
        full_name="Nodir",
    )
    await handle_staff_order_callback(cb_preset, mock_fsm_state, mock_api_client, settings)
    mock_api_client.transition_order.assert_awaited_once_with(
        order_code="YM-104",
        target_status="cancelled",
        reason="Mahsulot tugagan",
        actor_name="Nodir",
        telegram_user_id=777001,
    )
    assert cb_preset.message.edit_text.await_args.kwargs["reply_markup"] is None

    # Step 3: custom cancel reason enters FSM state and completes on text reply
    mock_api_client.transition_order.reset_mock()
    cb_custom = _make_callback(
        data="ord:cancel:YM-105:custom",
        user_id=777001,
        chat_id=settings.staff_group_chat_id,
    )
    await handle_staff_order_callback(cb_custom, mock_fsm_state, mock_api_client, settings)
    mock_fsm_state.set_state.assert_awaited_once_with(CancelOrderStates.waiting_reason)

    reply_msg = _make_message(
        user_id=777001,
        chat_id=settings.staff_group_chat_id,
        full_name="Nodir",
        text="Mijoz ertaga olishni xohladi",
    )
    await handle_custom_cancel_reason(reply_msg, mock_fsm_state, mock_bot, mock_api_client, settings)
    mock_api_client.transition_order.assert_awaited_once_with(
        order_code="YM-105",
        target_status="cancelled",
        reason="Mijoz ertaga olishni xohladi",
        actor_name="Nodir",
        telegram_user_id=777001,
    )
    mock_bot.edit_message_text.assert_awaited_once()
    assert "YM-105" in reply_msg.answer.await_args.args[0]


@pytest.mark.asyncio
async def test_today_command_owner_gating(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    non_owner_msg = _make_message(user_id=999999, chat_id=999999)
    await handle_owner_today(non_owner_msg, mock_fsm_state, mock_api_client, settings)
    mock_api_client.get_owner_today.assert_not_awaited()
    assert "egasi" in non_owner_msg.answer.await_args.args[0]

    mock_api_client.get_owner_today.return_value = {
        "date": "2026-12-27",
        "revenue": 2450000,
        "orders_count": 32,
        "completed_count": 25,
        "cancelled_count": 2,
        "reserved_count": 5,
        "cashback_issued": 64000,
        "low_stock_count": 4,
        "expiring_soon_count": 3,
        "top_products": [{"name": "Sut 1L", "qty": 18, "revenue": 252000}],
    }
    owner_msg = _make_message(user_id=111111, chat_id=111111)
    await handle_owner_today(owner_msg, mock_fsm_state, mock_api_client, settings)
    mock_api_client.get_owner_today.assert_awaited_once_with(telegram_user_id=111111)
    report = owner_msg.answer.await_args.args[0]
    assert "2 450 000 so'm" in report
    assert "64 000 so'm" in report
    assert "Sut 1L" in report


@pytest.mark.asyncio
async def test_catalog_deals_search_and_cashback(
    settings,
    mock_api_client,
    mock_fsm_state,
) -> None:
    mock_api_client.get_catalog.return_value = {
        "categories": [],
        "products": [
            {
                "name_uz": "Musaffo Sut 1L",
                "price": 12000,
                "old_price": 15000,
                "discount_percent": 20,
                "unit": "dona",
                "stock": 8,
            }
        ],
    }
    msg = _make_message(user_id=555001)
    await handle_deals(msg, mock_fsm_state, mock_api_client, settings)
    deals_text = msg.answer.await_args.args[0]
    assert "Musaffo Sut 1L" in deals_text
    assert "12 000 so'm" in deals_text
    assert "(-20%)" in deals_text

    cmd = CommandObject(prefix="/", command="search", args="sut")
    await handle_search_command(msg, cmd, mock_fsm_state, mock_api_client, settings)
    mock_api_client.get_catalog.assert_awaited_with(search="sut", telegram_user_id=555001)

    mock_api_client.get_cashback.return_value = {
        "linked": True,
        "full_name": "Aziz",
        "balance": 14000,
        "transactions": [
            {"amount": 4000, "description": "YM-104", "created_at": "2026-12-27T08:00:00Z"},
        ],
    }
    await handle_cashback(msg, mock_fsm_state, mock_api_client, settings)
    cb_text = msg.answer.await_args.args[0]
    assert "14 000 so'm" in cb_text
    assert "+4 000 so'm" in cb_text
