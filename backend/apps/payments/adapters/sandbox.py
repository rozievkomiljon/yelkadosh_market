import hashlib
import hmac

from django.conf import settings

from apps.core.utils import normalize_order_code
from apps.orders.models import Order

from ..models import PaymentTransaction
from ..services import mark_order_paid_via_webhook
from .base import PaymentAdapter


class SandboxAdapter(PaymentAdapter):
    provider = PaymentTransaction.Provider.SANDBOX

    @staticmethod
    def sign_body(raw_body: bytes, secret: str) -> str:
        return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

    def create_checkout(self, order: Order) -> dict:
        return {
            "provider": self.provider,
            "order_code": order.code,
            "amount": int(order.total),
            "checkout_url": f"/orders/{order.code.lstrip('#')}?sandbox_pay=1",
        }

    def handle_webhook(self, request) -> tuple[dict, int]:
        if not getattr(settings, "PAYMENT_SANDBOX", False):
            return {"detail": "Sandbox payment adapter is disabled."}, 403

        secret = getattr(settings, "PAYMENT_SANDBOX_SECRET", "") or ""
        provided = (request.headers.get("X-Sandbox-Signature") or "").strip().lower()
        expected = self.sign_body(request.body or b"", secret).lower()
        if not secret or not provided or not hmac.compare_digest(provided, expected):
            return {"detail": "Invalid sandbox signature."}, 403

        code = normalize_order_code(request.data.get("order_code", ""))
        external_id = str(request.data.get("external_id") or "").strip()
        try:
            amount = int(request.data.get("amount") or 0)
        except (ValueError, TypeError):
            return {"detail": "Invalid amount."}, 400
        order = Order.objects.filter(code=code).first()
        if not order:
            return {"detail": "Order not found."}, 404
        if not external_id:
            return {"detail": "external_id required."}, 400

        try:
            tx, updated_order, changed = mark_order_paid_via_webhook(
                order_id=order.id,
                provider=self.provider,
                external_id=external_id,
                amount=amount,
                raw_payload=dict(request.data),
            )
        except ValueError as exc:
            return {"detail": str(exc)}, 400

        return (
            {
                "ok": True,
                "provider": self.provider,
                "order_code": updated_order.code,
                "payment_status": updated_order.payment_status,
                "order_status": updated_order.status,
                "transaction_id": tx.id,
                "changed": changed,
            },
            200,
        )
