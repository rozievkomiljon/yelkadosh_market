"""Shared pytest fixtures for bot tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.config import Settings
from app.i18n import clear_user_langs


@pytest.fixture(autouse=True)
def reset_languages() -> None:
    clear_user_langs()


@pytest.fixture
def settings() -> Settings:
    return Settings(
        BOT_TOKEN="123456:TEST_TOKEN",
        BOT_USERNAME="yelkadosh_market_bot",
        BOT_MODE="polling",
        DJANGO_INTERNAL_URL="http://backend:8000/api/v1/internal",
        INTERNAL_SERVICE_KEY="super-secret-internal-key",
        STAFF_GROUP_CHAT_ID=-1001234567890,
        OWNER_TELEGRAM_IDS="111111, 222222",
        SITE_URL="https://yelkadosh.uz",
        THROTTLE_RATE_SECONDS=0.5,
    )


@pytest.fixture
def mock_bot() -> MagicMock:
    bot = MagicMock()
    bot.send_message = AsyncMock(return_value=MagicMock(message_id=99))
    bot.edit_message_text = AsyncMock(return_value=MagicMock())
    return bot


@pytest.fixture
def mock_api_client() -> MagicMock:
    client = MagicMock()
    client.link_telegram = AsyncMock()
    client.get_catalog = AsyncMock()
    client.get_cashback = AsyncMock()
    client.transition_order = AsyncMock()
    client.get_owner_today = AsyncMock()
    return client


@pytest.fixture
def mock_fsm_state() -> MagicMock:
    state = MagicMock()
    data: dict = {}

    async def clear() -> None:
        data.clear()
        state._current = None

    async def set_state(value) -> None:
        state._current = value

    async def update_data(**kwargs) -> dict:
        data.update(kwargs)
        return dict(data)

    async def get_data() -> dict:
        return dict(data)

    state._current = None
    state.clear = AsyncMock(side_effect=clear)
    state.set_state = AsyncMock(side_effect=set_state)
    state.update_data = AsyncMock(side_effect=update_data)
    state.get_data = AsyncMock(side_effect=get_data)
    return state
