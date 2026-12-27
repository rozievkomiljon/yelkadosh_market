"""Tests for DjangoInternalClient using httpx.MockTransport."""

from __future__ import annotations

import json

import httpx
import pytest

from app.api_client import (
    ConflictAPIError,
    DjangoInternalClient,
    NotFoundAPIError,
    UnauthorizedAPIError,
)


@pytest.mark.asyncio
async def test_link_telegram_sends_headers_and_payload() -> None:
    captured: dict = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["headers"] = dict(request.headers)
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "linked": True,
                "order_code": "YM-104",
                "status": "reserved",
                "status_label_uz": "Band qilingan",
                "total": 42000,
                "cashback_balance": 3500,
            },
        )

    transport = httpx.MockTransport(handler)
    async with DjangoInternalClient(
        base_url="http://backend:8000/api/v1/internal/",
        internal_service_key="secret-123",
        transport=transport,
    ) as client:
        data = await client.link_telegram(
            telegram_id=555001,
            telegram_username="aziz",
            order_code="YM-104",
        )

    assert captured["method"] == "POST"
    assert captured["url"] == "http://backend:8000/api/v1/internal/bot/link/"
    assert captured["headers"]["x-internal-service-key"] == "secret-123"
    assert captured["headers"]["x-telegram-user-id"] == "555001"
    assert captured["body"] == {
        "telegram_id": 555001,
        "telegram_username": "aziz",
        "order_code": "YM-104",
    }
    assert data["linked"] is True
    assert data["order_code"] == "YM-104"


@pytest.mark.asyncio
async def test_catalog_cashback_transition_and_owner_endpoints() -> None:
    seen_requests: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, request.url.path + ("?" + request.url.query.decode() if request.url.query else "")))
        if request.url.path.endswith("/bot/catalog/"):
            return httpx.Response(200, json={"categories": [{"slug": "drinks"}], "products": []})
        if request.url.path.endswith("/bot/cashback/"):
            return httpx.Response(200, json={"linked": True, "balance": 12000, "transactions": []})
        if request.url.path.endswith("/bot/orders/YM-104/transition/"):
            body = json.loads(request.content.decode("utf-8"))
            assert body == {"target_status": "preparing", "actor_name": "Ali"}
            return httpx.Response(200, json={"order_code": "YM-104", "status": "preparing"})
        if request.url.path.endswith("/bot/owner/today/"):
            return httpx.Response(200, json={"date": "2026-12-27", "revenue": 1500000})
        return httpx.Response(404, json={"detail": "Not found"})

    transport = httpx.MockTransport(handler)
    async with DjangoInternalClient(
        base_url="http://backend:8000/api/v1/internal",
        internal_service_key="secret-123",
        transport=transport,
    ) as client:
        cat = await client.get_catalog(category="drinks", deals=True, telegram_user_id=77)
        cb = await client.get_cashback(77)
        tr = await client.transition_order("YM-104", "preparing", actor_name="Ali", telegram_user_id=88)
        today = await client.get_owner_today(telegram_user_id=111111)

    assert cat["categories"] == [{"slug": "drinks"}]
    assert cb["balance"] == 12000
    assert tr["status"] == "preparing"
    assert today["revenue"] == 1500000
    assert any(path.endswith("category=drinks&deals=1") for _, path in seen_requests)
    assert any(path.endswith("telegram_id=77") for _, path in seen_requests)


@pytest.mark.asyncio
async def test_error_mapping() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if "403" in request.url.path:
            return httpx.Response(403, json={"detail": "Invalid key"})
        if "404" in request.url.path:
            return httpx.Response(404, json={"detail": "Order missing"})
        return httpx.Response(409, json={"detail": "Already completed"})

    transport = httpx.MockTransport(handler)
    async with DjangoInternalClient(
        base_url="http://backend:8000/api/v1/internal",
        internal_service_key="bad",
        transport=transport,
    ) as client:
        with pytest.raises(UnauthorizedAPIError):
            await client._request("GET", "/403")
        with pytest.raises(NotFoundAPIError):
            await client._request("GET", "/404")
        with pytest.raises(ConflictAPIError) as exc_info:
            await client.transition_order("YM-999", "ready")
        assert "Already completed" in exc_info.value.detail


@pytest.mark.asyncio
async def test_get_retries_on_transient_503_and_429() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, json={"detail": "Temporary outage"})
        if calls == 2:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"detail": "Too many"})
        return httpx.Response(200, json={"categories": [], "products": []})

    transport = httpx.MockTransport(handler)
    async with DjangoInternalClient(
        base_url="http://backend:8000/api/v1/internal",
        internal_service_key="secret",
        max_retries=2,
        retry_backoff=0.0,
        transport=transport,
    ) as client:
        data = await client.get_catalog()

    assert calls == 3
    assert data == {"categories": [], "products": []}
