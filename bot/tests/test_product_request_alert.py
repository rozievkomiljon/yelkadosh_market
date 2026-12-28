"""Phase 3 (Growth v2): owner product_request alert formatting, HTML escaping & dispatch."""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer

from app.notifier import create_web_app, format_product_request


def test_format_product_request_uz() -> None:
    text = format_product_request(
        {
            "query_text": "grechka yormasi",
            "customer_name": "Ali",
            "customer_phone": "+998901234567",
            "count": 3,
        }
    )
    assert "Yangi tovar so'rovi" in text
    assert "grechka yormasi" in text
    assert "Ali" in text
    assert "+998901234567" in text
    assert "So'rovlar soni: <b>3</b>" in text


def test_format_product_request_ru() -> None:
    text = format_product_request({"query_text": "гречка", "count": 1}, lang="ru")
    assert "Новый запрос товара" in text
    assert "гречка" in text
    assert "Запросов: <b>1</b>" in text


def test_format_product_request_escapes_html() -> None:
    text = format_product_request(
        {
            "query_text": "<script>alert('x')</script>",
            "customer_name": "<b>Ali</b>",
            "customer_phone": "<i>998</i>",
        }
    )
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "<b>Ali</b>" not in text
    assert "&lt;b&gt;Ali&lt;/b&gt;" in text
    assert "<i>998</i>" not in text


def test_format_product_request_minimal_payload() -> None:
    text = format_product_request({"query_text": "kinoa"})
    assert "kinoa" in text
    assert "So'rovlar soni: <b>1</b>" in text
    # No customer lines when absent.
    assert "Mijoz:" not in text
    assert "Telefon:" not in text


@pytest.mark.asyncio
async def test_notify_product_request_dispatches_to_owners(settings, mock_bot) -> None:
    headers = {"X-Internal-Service-Key": settings.internal_service_key}
    app = create_web_app(mock_bot, settings)
    async with TestClient(TestServer(app)) as client:
        resp = await client.post(
            "/notify",
            headers=headers,
            json={
                "event": "product_request",
                "payload": {"query_text": "grechka", "customer_name": "Ali", "count": 2},
            },
        )
        assert resp.status == 200
        sent_ids = [c.kwargs["chat_id"] for c in mock_bot.send_message.await_args_list]
        assert set(sent_ids) == {111111, 222222}
        sent_text = mock_bot.send_message.await_args.kwargs["text"]
        assert "grechka" in sent_text
        assert "So'rovlar soni: <b>2</b>" in sent_text
