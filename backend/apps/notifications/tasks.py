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
    from django.utils import timezone

    from apps.orders.models import Order

    alerts = get_alerts_data()
    expiring = alerts["expiring_soon"]
    low_stock = alerts["low_stock"]
    open_orders_count = Order.objects.filter(
        status__in=[Order.Status.RECEIVED, Order.Status.PREPARING, Order.Status.READY]
    ).count()
    payload = {
        "type": "expiring_batches",
        "date": timezone.localdate().isoformat(),
        "open_orders_count": open_orders_count,
        "low_stock_count": len(low_stock),
        "expiring_soon_count": len(expiring),
        "count": len(expiring),
        "expiring_items": expiring,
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
        "alert_type": "low_stock",
        "type": "low_stock",
        "count": len(low_stock),
        "items": low_stock,
        "message": "\n".join(
            f"• {item['name_uz']} — {item['available_stock']} {item['unit']}"
            for item in low_stock[:10]
        ),
    }
    if low_stock:
        notify_result = _post_to_bot("owner_alert", payload)
    else:
        notify_result = {"status": "skipped", "reason": "no_low_stock_items"}
    return {"low_stock_count": len(low_stock), "items": low_stock, "notification": notify_result}


@shared_task
def scan_nasiya_due_task() -> dict:
    from apps.nasiya.services import get_due_and_overdue_accounts

    summary = get_due_and_overdue_accounts()
    flagged = summary["all_flagged"]
    if not flagged:
        return {"flagged_count": 0, "notification": {"status": "skipped", "reason": "no_due_nasiya"}}

    owner_notify = _post_to_bot("nasiya_digest", summary)
    customer_sent = 0
    for acc in flagged:
        chat_id = acc.get("telegram_chat_id")
        if chat_id:
            res = _post_to_bot("nasiya_reminder", acc)
            if res.get("status") == "sent":
                customer_sent += 1

    return {
        "flagged_count": len(flagged),
        "overdue_count": summary["overdue_count"],
        "due_soon_count": summary["due_soon_count"],
        "customer_reminders_sent": customer_sent,
        "notification": owner_notify,
    }


@shared_task
def send_nightly_digest_task() -> dict:
    summary = get_owner_today_summary()
    notify_result = _post_to_bot("nightly_digest", summary)
    return {"summary": summary, "notification": notify_result}
