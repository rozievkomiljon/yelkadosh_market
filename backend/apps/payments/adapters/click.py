import hashlib
import hmac
from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction

from apps.core.utils import normalize_order_code
from apps.orders.models import Order

from ..models import PaymentTransaction
from ..services import mark_order_paid_via_webhook
from .base import PaymentAdapter


class ClickAdapter(PaymentAdapter):
    provider = PaymentTransaction.Provider.CLICK

    def _compute_sign(
        self,
        *,
        click_trans_id: str,
        service_id: str,
        merchant_trans_id: str,
        amount: str,
        action: str,
        sign_time: str,
        merchant_prepare_id: str = "",
    ) -> str:
        secret = getattr(settings, "CLICK_SECRET_KEY", "") or ""
        parts = [
            str(click_trans_id),
            str(service_id),
            secret,
            str(merchant_trans_id),
            str(merchant_prepare_id) if str(action) == "1" else "",
            str(amount),
            str(action),
            str(sign_time),
        ]
        raw = "".join(parts).encode("utf-8")
        return hashlib.md5(raw).hexdigest()

    def create_checkout(self, order: Order) -> dict:
        base_url = getattr(settings, "CLICK_CHECKOUT_URL", "https://my.click.uz/services/pay")
        params = urlencode(
            {
                "service_id": getattr(settings, "CLICK_SERVICE_ID", ""),
                "merchant_id": getattr(settings, "CLICK_MERCHANT_ID", ""),
                "amount": str(order.total),
                "transaction_param": order.code.lstrip("#"),
            }
        )
        return {
            "provider": self.provider,
            "order_code": order.code,
            "amount": int(order.total),
            "checkout_url": f"{base_url}?{params}",
        }

    def handle_webhook(self, request) -> tuple[dict, int]:
        data = request.data
        click_trans_id = str(data.get("click_trans_id", ""))
        service_id = str(data.get("service_id", ""))
        click_paydoc_id = str(data.get("click_paydoc_id", ""))
        merchant_trans_id = str(data.get("merchant_trans_id", ""))
        merchant_prepare_id = str(data.get("merchant_prepare_id", ""))
        amount_raw = str(data.get("amount", ""))
        action = str(data.get("action", ""))
        error_code = str(data.get("error", "0"))
        sign_time = str(data.get("sign_time", ""))
        sign_string = str(data.get("sign_string", "")).lower()

        secret = getattr(settings, "CLICK_SECRET_KEY", "") or ""
        if not secret:
            return {"error": -1, "error_note": "CLICK_SECRET_KEY not configured"}, 500

        expected = self._compute_sign(
            click_trans_id=click_trans_id,
            service_id=service_id,
            merchant_trans_id=merchant_trans_id,
            merchant_prepare_id=merchant_prepare_id,
            amount=amount_raw,
            action=action,
            sign_time=sign_time,
        ).lower()
        if not sign_string or not hmac.compare_digest(sign_string, expected):
            return {"error": -1, "error_note": "SIGN CHECK FAILED"}, 200

        code = normalize_order_code(merchant_trans_id)
        order = Order.objects.filter(code=code).first()
        if not order:
            return {"error": -5, "error_note": "Order does not exist"}, 200

        try:
            amount_int = int(round(float(amount_raw)))
        except (ValueError, TypeError):
            return {"error": -2, "error_note": "Incorrect parameter amount"}, 200

        if amount_int != int(order.total):
            return {"error": -2, "error_note": "Incorrect parameter amount"}, 200

        if action == "0":  # Prepare
            if order.payment_status == Order.PaymentStatus.PAID:
                return {"error": -4, "error_note": "Already paid"}, 200
            if order.status == Order.Status.CANCELLED:
                return {"error": -9, "error_note": "Transaction cancelled"}, 200
            with transaction.atomic():
                tx, _ = PaymentTransaction.objects.get_or_create(
                    provider=self.provider,
                    external_id=click_trans_id,
                    defaults={
                        "order": order,
                        "amount": amount_int,
                        "state": PaymentTransaction.State.PENDING,
                        "raw_payload": dict(data),
                    },
                )
                if not tx.prepare_id:
                    tx.prepare_id = str(tx.id)
                    tx.save(update_fields=["prepare_id", "updated_at"])
            return (
                {
                    "click_trans_id": click_trans_id,
                    "merchant_trans_id": merchant_trans_id,
                    "merchant_prepare_id": tx.prepare_id,
                    "error": 0,
                    "error_note": "Success",
                },
                200,
            )

        if action == "1":  # Complete
            if int(error_code) < 0:
                PaymentTransaction.objects.filter(
                    provider=self.provider, external_id=click_trans_id
                ).update(state=PaymentTransaction.State.FAILED)
                return {
                    "click_trans_id": click_trans_id,
                    "merchant_trans_id": merchant_trans_id,
                    "merchant_confirm_id": merchant_prepare_id,
                    "error": int(error_code),
                    "error_note": "Cancelled",
                }, 200

            tx, _order, _changed = mark_order_paid_via_webhook(
                order_id=order.id,
                provider=self.provider,
                external_id=click_trans_id,
                amount=amount_int,
                raw_payload={**dict(data), "click_paydoc_id": click_paydoc_id},
            )
            return (
                {
                    "click_trans_id": click_trans_id,
                    "merchant_trans_id": merchant_trans_id,
                    "merchant_confirm_id": tx.prepare_id or str(tx.id),
                    "error": 0,
                    "error_note": "Success",
                },
                200,
            )

        return {"error": -3, "error_note": "Action not found"}, 200
