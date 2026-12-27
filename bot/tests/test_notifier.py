"""Tests for aiohttp `/health` and `/notify` receiver and all 5 event formatters."""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer

from app.notifier import (
    create_web_app,
    format_morning_digest,
    format_nightly_digest,
    format_order_created,
    format_order_status_changed,
    format_owner_alert,
)


def test_format_all_five_event_types() -> None:
    # 1. order_created
    text, markup = format_order_created(
        {
            "order_code": "YM-104",
            "status": "reserved",
            "customer_name": "Malika",
            "phone": "+998901234567",
            "total": 42000,
            "items": [{"name": "Non", "qty": 2, "subtotal": 8000}],
        }
    )
    assert "YM-104" in text
    assert "Malika" in text
    assert "42 000 so'm" in text
    assert markup is not None
    cbs = [b.callback_data for row in markup.inline_keyboard for b in row]
    assert cbs == ["ord:preparing:YM-104", "ord:cancel_menu:YM-104"]

    # 2. order_status_changed
    status_text = format_order_status_changed(
        {
            "order_code": "YM-104",
            "status": "ready",
            "total": 42000,
            "cashback_earned": 1500,
        }
    )
    assert "YM-104" in status_text
    assert "Olib ketishga tayyor" in status_text
    assert "+1 500 so'm" in status_text

    # 3. owner_alert
    alert_text = format_owner_alert(
        {
            "alert_type": "quick_discount",
            "product_name": "Yogurt 500ml",
            "discount_percent": 30,
            "new_price": 14000,
            "actor_name": "Sardor",
        }
    )
    assert "Yogurt 500ml" in alert_text
    assert "-30%" in alert_text
    assert "14 000 so'm" in alert_text

    # 4. morning_digest
    morning = format_morning_digest(
        {
            "date": "2026-12-27",
            "open_orders_count": 3,
            "low_stock_count": 5,
            "expiring_soon_count": 2,
            "active_deals_count": 7,
            "expiring_items": [{"name": "Kefir", "expires_at": "2026-12-28"}],
        }
    )
    assert "Ertalabki xulosa" in morning
    assert "Kefir" in morning

    # 5. nightly_digest
    nightly = format_nightly_digest(
        {
            "date": "2026-12-27",
            "revenue": 3100000,
            "orders_count": 40,
            "completed_count": 35,
            "cancelled_count": 3,
            "cashback_issued": 85000,
            "low_stock_count": 4,
            "top_products": [{"name": "Choy", "qty": 12}],
        }
    )
    assert "Kunlik yakun" in nightly
    assert "3 100 000 so'm" in nightly
    assert "Choy" in nightly


@pytest.mark.asyncio
async def test_health_endpoint(settings, mock_bot) -> None:
    app = create_web_app(mock_bot, settings)
    async with TestClient(TestServer(app)) as client:
        resp = await client.get("/health")
        assert resp.status == 200
        body = await resp.json()
        assert body == {"status": "ok"}


@pytest.mark.asyncio
async def test_notify_rejects_bad_or_missing_key(settings, mock_bot) -> None:
    app = create_web_app(mock_bot, settings)
    async with TestClient(TestServer(app)) as client:
        resp_missing = await client.post("/notify", json={"event": "morning_digest", "payload": {}})
        assert resp_missing.status == 403

        resp_bad = await client.post(
            "/notify",
            headers={"X-Internal-Service-Key": "wrong-key"},
            json={"event": "morning_digest", "payload": {}},
        )
        assert resp_bad.status == 403
    mock_bot.send_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_notify_accepts_valid_key_and_dispatches_all_events(settings, mock_bot) -> None:
    headers = {"X-Internal-Service-Key": settings.internal_service_key}
    app = create_web_app(mock_bot, settings)
    async with TestClient(TestServer(app)) as client:
        # order_created -> staff group with inline keyboard
        r1 = await client.post(
            "/notify",
            headers=headers,
            json={
                "event": "order_created",
                "payload": {"order_code": "YM-104", "status": "reserved", "total": 14000},
            },
        )
        assert r1.status == 200
        assert mock_bot.send_message.await_args.kwargs["chat_id"] == settings.staff_group_chat_id
        assert mock_bot.send_message.await_args.kwargs["reply_markup"] is not None

        # order_status_changed -> customer chat
        mock_bot.send_message.reset_mock()
        r2 = await client.post(
            "/notify",
            headers=headers,
            json={
                "event": "order_status_changed",
                "payload": {
                    "telegram_id": 555001,
                    "order_code": "YM-104",
                    "status": "ready",
                },
            },
        )
        assert r2.status == 200
        assert mock_bot.send_message.await_args.kwargs["chat_id"] == 555001

        # owner_alert -> both owners
        mock_bot.send_message.reset_mock()
        r3 = await client.post(
            "/notify",
            headers=headers,
            json={
                "event": "owner_alert",
                "payload": {"alert_type": "low_stock", "product_name": "Sut", "stock_qty": 2},
            },
        )
        assert r3.status == 200
        sent_ids = [c.kwargs["chat_id"] for c in mock_bot.send_message.await_args_list]
        assert set(sent_ids) == {111111, 222222}

        # morning_digest -> owners + staff group
        mock_bot.send_message.reset_mock()
        r4 = await client.post(
            "/notify",
            headers=headers,
            json={"event": "morning_digest", "payload": {"date": "2026-12-27"}},
        )
        assert r4.status == 200
        sent_ids = [c.kwargs["chat_id"] for c in mock_bot.send_message.await_args_list]
        assert set(sent_ids) == {111111, 222222, settings.staff_group_chat_id}

        # nightly_digest -> owners
        mock_bot.send_message.reset_mock()
        r5 = await client.post(
            "/notify",
            headers=headers,
            json={"event": "nightly_digest", "payload": {"date": "2026-12-27", "revenue": 100000}},
        )
        assert r5.status == 200
        sent_ids = [c.kwargs["chat_id"] for c in mock_bot.send_message.await_args_list]
        assert set(sent_ids) == {111111, 222222}

        # unknown event -> 400
        r6 = await client.post(
            "/notify",
            headers=headers,
            json={"event": "unknown_event", "payload": {}},
        )
        assert r6.status == 400


@pytest.mark.asyncio
async def test_django_payload_parity_and_retry_after(settings, mock_bot) -> None:
    from unittest.mock import patch

    from aiogram.exceptions import TelegramRetryAfter
    from aiogram.methods import SendMessage

    from app.notifier import dispatch_event, format_morning_digest, format_nightly_digest

    # Django-shaped morning digest payload (count + items with name_uz/name_ru/expiry_date)
    morning_uz = format_morning_digest(
        {
            "date": "2026-12-27",
            "count": 2,
            "items": [{"name_uz": "Sut 1L", "name_ru": "Молоко 1л", "expiry_date": "2026-12-28"}],
        },
        lang="uz",
    )
    assert "<b>2</b>" in morning_uz
    assert "Sut 1L" in morning_uz

    morning_ru = format_morning_digest(
        {
            "date": "2026-12-27",
            "count": 2,
            "items": [{"name_uz": "Sut 1L", "name_ru": "Молоко 1л", "expiry_date": "2026-12-28"}],
        },
        lang="ru",
    )
    assert "Молоко 1л" in morning_ru

    # Django-shaped nightly digest payload (top_products with name_uz/name_ru/qty_sold)
    nightly_ru = format_nightly_digest(
        {
            "date": "2026-12-27",
            "revenue": 120000,
            "top_products": [{"name_uz": "Non", "name_ru": "Хлеб", "qty_sold": 14}],
        },
        lang="ru",
    )
    assert "Хлеб (14x)" in nightly_ru

    # order_status_changed accepts Django's `telegram_chat_id` and retries on TelegramRetryAfter
    mock_bot.send_message.reset_mock()
    retry_exc = TelegramRetryAfter(
        method=SendMessage(chat_id=555002, text="test"),
        message="Flood control",
        retry_after=0,
    )
    mock_bot.send_message.side_effect = [retry_exc, True]
    with patch("app.notifier.asyncio.sleep", return_value=None):
        result = await dispatch_event(
            mock_bot,
            settings,
            "order_status_changed",
            {"telegram_chat_id": 555002, "order_code": "#YM-200", "status": "ready"},
        )
    assert result["sent"] == 1
    assert result["failed"] == 0
    assert mock_bot.send_message.await_count == 2


def test_format_order_created_and_status_with_pickup_window_and_payment() -> None:
    payload = {
        "order_code": "#YM-202",
        "status": "received",
        "customer_name": "Jasur",
        "customer_phone": "+998901234567",
        "pickup_date": "2026-12-27",
        "pickup_start_time": "17:00",
        "pickup_end_time": "18:00",
        "payment_method": "cash",
        "total": 45000,
        "note": "Kesilgan non",
        "items": [],
    }
    text, _markup = format_order_created(payload, lang="uz")
    assert "2026-12-27 · 17:00–18:00" in text
    assert "NAQD" in text
    assert "Kesilgan non" in text

    st_text = format_order_status_changed({**payload, "status": "ready"}, lang="uz")
    assert "2026-12-27 · 17:00–18:00" in st_text

    # Verify user note HTML injection is strictly escaped
    xss_text, _ = format_order_created({**payload, "note": "<script>alert(1)</script>"}, lang="uz")
    assert "<script>" not in xss_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in xss_text
