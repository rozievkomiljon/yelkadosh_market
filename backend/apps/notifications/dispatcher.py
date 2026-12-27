import logging

logger = logging.getLogger(__name__)


def dispatch_notification(event: str, payload: dict) -> dict:
    from .tasks import send_bot_notification_task

    try:
        result = send_bot_notification_task.delay(event, payload)
        return getattr(result, "result", {"status": "queued", "event": event})
    except Exception as exc:
        logger.warning("Failed to dispatch notification event=%s: %s", event, exc)
        return {"status": "skipped", "event": event, "error": str(exc)}
