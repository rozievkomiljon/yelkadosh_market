import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.ai_sales import run_ai_sales_turn
from app.config import Settings


@pytest.mark.asyncio
async def test_ai_sales_deterministic_fallback_when_disabled_or_no_key():
    api = AsyncMock()
    api.get_catalog = AsyncMock(
        return_value={
            "products": [
                {"id": 7, "name_uz": "Musaffo sut", "name_ru": "Молоко Musaffo", "price": 14000, "available_stock": 10, "unit": "l"}
            ]
        }
    )
    settings = Settings(AI_BOT_ENABLED=False, LLM_API_KEY="", BOT_TOKEN="t")
    reply = await run_ai_sales_turn("sut", api, settings, lang="uz")
    assert reply.used_fallback is True
    assert "Musaffo sut" in reply.text
    assert "14 000" in reply.text


@pytest.mark.asyncio
async def test_ai_sales_function_calling_search_and_draft():
    api = AsyncMock()
    api.get_catalog = AsyncMock(
        return_value={
            "products": [
                {"id": 12, "name_uz": "Pomidor", "name_ru": "Помидор", "price": 20000, "available_stock": 5, "unit": "kg"}
            ]
        }
    )

    def search_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "search_products",
                                        "arguments": json.dumps({"query": "pomidor"}),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    settings = Settings(AI_BOT_ENABLED=True, LLM_API_KEY="sk-test", BOT_TOKEN="t")
    reply = await run_ai_sales_turn(
        "pomidor bormi?",
        api,
        settings,
        lang="uz",
        transport=httpx.MockTransport(search_handler),
    )
    assert reply.used_fallback is False
    assert reply.tool_calls == ["search_products"]
    assert "Pomidor" in reply.text

    def draft_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": "create_order_draft",
                                        "arguments": json.dumps(
                                            {
                                                "items": [{"product_id": 12, "quantity": 2}],
                                                "customer_name": "Ali",
                                                "customer_phone": "+998901112233",
                                            }
                                        ),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    draft_reply = await run_ai_sales_turn(
        "2 kg pomidor +998901112233",
        api,
        settings,
        lang="uz",
        transport=httpx.MockTransport(draft_handler),
    )
    assert draft_reply.pending_draft is not None
    assert draft_reply.pending_draft["items"] == [{"product_id": 12, "quantity": 2}]
    assert "Tasdiqlaysizmi" in draft_reply.text


@pytest.mark.asyncio
async def test_ai_sales_fallback_on_timeout():
    api = AsyncMock()
    api.get_catalog = AsyncMock(return_value={"products": []})

    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    settings = Settings(AI_BOT_ENABLED=True, LLM_API_KEY="sk-test", BOT_TOKEN="t")
    reply = await run_ai_sales_turn(
        "olma",
        api,
        settings,
        lang="uz",
        transport=httpx.MockTransport(timeout_handler),
    )
    assert reply.used_fallback is True
    assert "topilmadi" in reply.text
