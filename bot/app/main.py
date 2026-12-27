"""Bot entrypoint supporting polling and webhook modes alongside `/notify` server."""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web

from app.api_client import DjangoInternalClient
from app.config import Settings, get_settings
from app.handlers import setup_routers
from app.middlewares import ThrottlingMiddleware
from app.notifier import create_web_app

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
    )


def build_dispatcher(settings: Settings, api_client: DjangoInternalClient) -> Dispatcher:
    """Create configured aiogram Dispatcher with middlewares, routers, and deps."""
    dp = Dispatcher(storage=MemoryStorage())
    dp["settings"] = settings
    dp["api_client"] = api_client

    throttler = ThrottlingMiddleware(rate_seconds=settings.throttle_rate_seconds)
    dp.message.middleware(throttler)
    dp.callback_query.middleware(throttler)

    for router in setup_routers():
        dp.include_router(router)
    return dp


async def run_polling_mode(
    bot: Bot,
    dp: Dispatcher,
    settings: Settings,
) -> None:
    """Run aiohttp `/notify` + `/health` concurrently with Telegram long polling."""
    app = create_web_app(bot, settings)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=settings.notify_host, port=settings.notify_port)
    await site.start()
    logger.info(
        "Notifier HTTP server listening on %s:%s (polling mode)",
        settings.notify_host,
        settings.notify_port,
    )

    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await runner.cleanup()


async def run_webhook_mode(
    bot: Bot,
    dp: Dispatcher,
    settings: Settings,
) -> None:
    """Run single aiohttp server handling `/tg/webhook`, `/notify`, and `/health`."""
    if not settings.webhook_base_url:
        raise ValueError("WEBHOOK_BASE_URL must be configured when BOT_MODE=webhook")

    webhook_url = f"{settings.webhook_base_url}{settings.webhook_path}"

    async def on_startup(bot_instance: Bot) -> None:
        await bot_instance.set_webhook(
            url=webhook_url,
            secret_token=settings.webhook_secret or None,
            allowed_updates=dp.resolve_used_update_types(),
        )
        logger.info("Telegram webhook registered at %s", webhook_url)

    async def on_shutdown(bot_instance: Bot) -> None:
        await bot_instance.delete_webhook(drop_pending_updates=False)

    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    app = create_web_app(bot, settings, dispatcher=dp)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=settings.notify_host, port=settings.notify_port)
    await site.start()
    logger.info(
        "Webhook & Notifier HTTP server listening on %s:%s (webhook mode)",
        settings.notify_host,
        settings.notify_port,
    )

    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    configure_logging()
    settings = get_settings()

    if not settings.bot_token:
        logger.error("BOT_TOKEN is not set. Exiting.")
        raise SystemExit(1)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    api_client = DjangoInternalClient(
        base_url=settings.django_internal_url,
        internal_service_key=settings.internal_service_key,
        timeout=settings.request_timeout_seconds,
    )
    dp = build_dispatcher(settings, api_client)

    try:
        if settings.bot_mode == "webhook":
            await run_webhook_mode(bot, dp, settings)
        else:
            await run_polling_mode(bot, dp, settings)
    finally:
        await api_client.aclose()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")
