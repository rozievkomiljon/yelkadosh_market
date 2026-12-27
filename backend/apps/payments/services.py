from django.db import transaction
from django.utils import timezone

from apps.audit.services import log_audit
from apps.orders.models import Order
from apps.orders.services import build_order_notification_payload

from .models import PaymentTransaction


def _dispatch_order_paid_notifications(order: Order, provider: str) -> None:
    def _send():
        from apps.notifications.dispatcher import dispatch_notification

        payload = build_order_notification_payload(order)
        payload["payment_method"] = f"online ({provider})"
        payload["payment_status"] = order.payment_status
        dispatch_notification("order_status_changed", payload)
        dispatch_notification(
            "owner_alert",
            {
                "alert_type": "payment_paid",
                "title": f"Onlayn to'lov qabul qilindi ({provider.upper()})",
                "order_code": order.code,
                "new_price": order.total,
                "notify_staff": True,
                "audience": "all",
            },
        )

    transaction.on_commit(_send)


def mark_order_paid_via_webhook(
    *,
    order_id: int,
    provider: str,
    external_id: str,
    amount: int,
    raw_payload: dict | None = None,
    auto_prepare: bool | None = None,
) -> tuple[PaymentTransaction, Order, bool]:
    """Atomically and idempotently record paid webhook and transition order."""
    from django.conf import settings

    should_prepare = (
        bool(auto_prepare)
        if auto_prepare is not None
        else bool(getattr(settings, "PAYMENT_AUTO_PREPARE", True))
    )

    with transaction.atomic():
        order = Order.objects.select_for_update().select_related("pickup_slot").filter(pk=order_id).first()
        if not order:
            raise ValueError("Order not found")

        if int(amount) != int(order.total):
            raise ValueError("Amount mismatch")

        tx = (
            PaymentTransaction.objects.select_for_update()
            .filter(provider=provider, external_id=str(external_id))
            .first()
        )
        if tx and tx.state == PaymentTransaction.State.PAID:
            return tx, order, False

        now = timezone.now()
        if not tx:
            tx = PaymentTransaction.objects.create(
                order=order,
                provider=provider,
                external_id=str(external_id),
                amount=int(amount),
                state=PaymentTransaction.State.PAID,
                raw_payload=raw_payload or {},
                paid_at=now,
            )
        else:
            tx.state = PaymentTransaction.State.PAID
            tx.paid_at = now
            tx.raw_payload = raw_payload or tx.raw_payload
            tx.save(update_fields=["state", "paid_at", "raw_payload", "updated_at"])

        order_updated_fields = []
        old_status = order.status
        already_paid = order.payment_status == Order.PaymentStatus.PAID
        if not already_paid:
            order.payment_status = Order.PaymentStatus.PAID
            order_updated_fields.append("payment_status")
        if should_prepare and order.status == Order.Status.RECEIVED:
            order.status = Order.Status.PREPARING
            order_updated_fields.append("status")

        if order_updated_fields:
            order_updated_fields.append("updated_at")
            order.save(update_fields=order_updated_fields)

            log_audit(
                actor=None,
                actor_name=f"Payment:{provider}",
                action="payment_webhook_paid",
                entity_type="order",
                entity_id=order.code,
                old_value={"status": old_status, "payment_status": Order.PaymentStatus.PENDING},
                new_value={
                    "status": order.status,
                    "payment_status": order.payment_status,
                    "provider": provider,
                    "external_id": str(external_id),
                    "amount": int(amount),
                },
                reason=f"Onlayn to'lov ({provider}) webhook orqali tasdiqlandi",
            )
            _dispatch_order_paid_notifications(order, provider)

    return tx, order, not already_paid
