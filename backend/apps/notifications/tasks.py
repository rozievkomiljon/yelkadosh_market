import logging

import httpx
from celery import shared_task
from django.conf import settings

from apps.analytics.services import get_alerts_data, get_owner_today_summary

logger = logging.getLogger(__name__)


def _post_to_bot(event: str, payload: dict) -> dict:
    url = (getattr(settings, "BOT_NOTIFY_URL", "") or "").strip()
    if not url:
        return {"status": "skipped", "event": event, "reason": "BOT_NOTIFY_URL not configured"}

    headers = {
        "Content-Type": "application/json",
        "X-Internal-Service-Key": getattr(settings, "INTERNAL_SERVICE_KEY", ""),
    }
    try:
        with httpx.Client(timeout=5.0) as client:
            response = client.post(url, json={"event": event, "payload": payload}, headers=headers)
            response.raise_for_status()
            return {"status": "sent", "event": event, "http_status": response.status_code}
    except Exception as exc:
        logger.warning("Bot notification delivery failed event=%s url=%s err=%s", event, url, exc)
        return {"status": "failed", "event": event, "error": str(exc)}


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def send_bot_notification_task(self, event: str, payload: dict) -> dict:
    result = _post_to_bot(event, payload)
    if result.get("status") == "failed" and not getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        raise self.retry(exc=RuntimeError(result.get("error", "notification failed")))
    return result


@shared_task
def scan_expiring_batches_task() -> dict:
    alerts = get_alerts_data()
    expiring = alerts["expiring_soon"]
    payload = {
        "type": "expiring_batches",
        "count": len(expiring),
        "items": expiring,
    }
    if expiring:
        notify_result = _post_to_bot("morning_digest", payload)
    else:
        notify_result = {"status": "skipped", "reason": "no_expiring_batches"}
    return {"expiring_count": len(expiring), "items": expiring, "notification": notify_result}


@shared_task
def scan_low_stock_task() -> dict:
    alerts = get_alerts_data()
    low_stock = alerts["low_stock"]
    payload = {
        "type": "low_stock",
        "count": len(low_stock),
        "items": low_stock,
    }
    if low_stock:
        notify_result = _post_to_bot("owner_alert", payload)
    else:
        notify_result = {"status": "skipped", "reason": "no_low_stock_items"}
    return {"low_stock_count": len(low_stock), "items": low_stock, "notification": notify_result}


@shared_task
def send_nightly_digest_task() -> dict:
    summary = get_owner_today_summary()
    notify_result = _post_to_bot("nightly_digest", summary)
    return {"summary": summary, "notification": notify_result}
