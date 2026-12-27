"""Role helpers and lightweight anti-spam throttling middleware."""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.config import Settings
from app.i18n import get_user_lang, t


def is_owner(user_id: int | None, settings: Settings) -> bool:
    """Return True if the Telegram user ID is listed in OWNER_TELEGRAM_IDS."""
    if user_id is None:
        return False
    return int(user_id) in settings.owner_telegram_ids


def is_staff_context(
    chat_id: int | None,
    user_id: int | None,
    settings: Settings,
) -> bool:
    """Return True if the action originates from STAFF_GROUP_CHAT_ID or an owner."""
    if is_owner(user_id, settings):
        return True
    if settings.staff_group_chat_id and chat_id is not None:
        return int(chat_id) == int(settings.staff_group_chat_id)
    return False


class ThrottlingMiddleware(BaseMiddleware):
    """Lightweight per-user rate limiter for messages and customer callbacks."""

    def __init__(self, rate_seconds: float = 0.5) -> None:
        self.rate_seconds = max(0.0, rate_seconds)
        self._last_seen: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if self.rate_seconds <= 0:
            return await handler(event, data)

        user = getattr(event, "from_user", None)
        user_id = getattr(user, "id", None)
        if user_id is None:
            return await handler(event, data)

        settings: Settings | None = data.get("settings")
        if settings is not None:
            if is_owner(user_id, settings):
                return await handler(event, data)
            if isinstance(event, CallbackQuery) and event.data and event.data.startswith("ord:"):
                return await handler(event, data)

        now = time.monotonic()
        last = self._last_seen.get(user_id)
        if last is not None and (now - last) < self.rate_seconds:
            lang = get_user_lang(user_id)
            if isinstance(event, CallbackQuery):
                await event.answer(t("throttled", lang), show_alert=False)
                return None
            if isinstance(event, Message):
                return None

        self._last_seen[user_id] = now
        # Opportunistic cleanup so the map stays bounded.
        if len(self._last_seen) > 10_000:
            cutoff = now - max(self.rate_seconds * 4, 10.0)
            self._last_seen = {uid: ts for uid, ts in self._last_seen.items() if ts >= cutoff}

        return await handler(event, data)
