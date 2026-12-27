import base64
import hmac

from django.conf import settings
from django.utils import timezone

from apps.core.utils import normalize_order_code
from apps.orders.models import Order

from ..models import PaymentTransaction
from ..services import mark_order_paid_via_webhook
from .base import PaymentAdapter


class PaymeAdapter(PaymentAdapter):
    provider = PaymentTransaction.Provider.PAYME

    def _verify_auth(self, request) -> bool:
        expected_key = getattr(settings, "PAYME_MERCHANT_KEY", "") or ""
        if not expected_key:
            return False
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Basic "):
            return False
        try:
            decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
        except Exception:
            return False
        if ":" not in decoded:
            return False
        _user, provided_key = decoded.split(":", 1)
        return hmac.compare_digest(provided_key, expected_key)

    def _error(self, rpc_id, code: int, message: str) -> tuple[dict, int]:
        return (
            {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": code, "message": {"uz": message, "ru": message, "en": message}},
            },
            200,
        )

    def create_checkout(self, order: Order) -> dict:
        merchant_id = getattr(settings, "PAYME_MERCHANT_ID", "") or ""
        base_url = getattr(settings, "PAYME_CHECKOUT_URL", "https://checkout.paycom.uz").rstrip("/")
        amount_tiyin = int(order.total) * 100
        raw_params = f"m={merchant_id};ac.order_code={order.code.lstrip('#')};a={amount_tiyin}"
        encoded = base64.b64encode(raw_params.encode("utf-8")).decode("utf-8")
        return {
            "provider": self.provider,
            "order_code": order.code,
            "amount": int(order.total),
            "amount_tiyin": amount_tiyin,
            "checkout_url": f"{base_url}/{encoded}",
        }

    def handle_webhook(self, request) -> tuple[dict, int]:
        rpc_id = request.data.get("id")
        if not self._verify_auth(request):
            return self._error(rpc_id, -32504, "Unauthorized")

        method = request.data.get("method")
        params = request.data.get("params") or {}

        if method == "CheckPerformTransaction":
            order_code = normalize_order_code((params.get("account") or {}).get("order_code", ""))
            order = Order.objects.filter(code=order_code).first()
            if not order:
                return self._error(rpc_id, -31050, "Order not found")
            if int(params.get("amount") or 0) != int(order.total) * 100:
                return self._error(rpc_id, -31001, "Incorrect amount")
            if order.payment_status == Order.PaymentStatus.PAID or order.status == Order.Status.CANCELLED:
                return self._error(rpc_id, -31008, "Order cannot be paid")
            return {"jsonrpc": "2.0", "id": rpc_id, "result": {"allow": True}}, 200

        if method == "CreateTransaction":
            ext_id = str(params.get("id") or "")
            order_code = normalize_order_code((params.get("account") or {}).get("order_code", ""))
            order = Order.objects.filter(code=order_code).first()
            if not order:
                return self._error(rpc_id, -31050, "Order not found")
            if int(params.get("amount") or 0) != int(order.total) * 100:
                return self._error(rpc_id, -31001, "Incorrect amount")
            tx, _ = PaymentTransaction.objects.get_or_create(
                provider=self.provider,
                external_id=ext_id,
                defaults={
                    "order": order,
                    "amount": int(order.total),
                    "state": PaymentTransaction.State.PENDING,
                    "raw_payload": dict(request.data),
                },
            )
            state_code = 2 if tx.state == PaymentTransaction.State.PAID else (-1 if tx.state == PaymentTransaction.State.CANCELLED else 1)
            return (
                {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {
                        "create_time": int(tx.created_at.timestamp() * 1000),
                        "transaction": str(tx.id),
                        "state": state_code,
                    },
                },
                200,
            )

        if method == "PerformTransaction":
            ext_id = str(params.get("id") or "")
            tx = PaymentTransaction.objects.select_related("order").filter(
                provider=self.provider, external_id=ext_id
            ).first()
            if not tx:
                return self._error(rpc_id, -31003, "Transaction not found")
            tx, _order, _changed = mark_order_paid_via_webhook(
                order_id=tx.order_id,
                provider=self.provider,
                external_id=ext_id,
                amount=int(tx.amount),
                raw_payload=dict(request.data),
            )
            perform_ms = int((tx.paid_at or timezone.now()).timestamp() * 1000)
            return (
                {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {"transaction": str(tx.id), "perform_time": perform_ms, "state": 2},
                },
                200,
            )

        if method == "CancelTransaction":
            ext_id = str(params.get("id") or "")
            tx = PaymentTransaction.objects.filter(provider=self.provider, external_id=ext_id).first()
            if not tx:
                return self._error(rpc_id, -31003, "Transaction not found")
            tx.state = PaymentTransaction.State.CANCELLED
            tx.save(update_fields=["state", "updated_at"])
            return (
                {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {
                        "transaction": str(tx.id),
                        "cancel_time": int(timezone.now().timestamp() * 1000),
                        "state": -1,
                    },
                },
                200,
            )

        if method == "CheckTransaction":
            ext_id = str(params.get("id") or "")
            tx = PaymentTransaction.objects.filter(provider=self.provider, external_id=ext_id).first()
            if not tx:
                return self._error(rpc_id, -31003, "Transaction not found")
            state_code = 2 if tx.state == PaymentTransaction.State.PAID else (-1 if tx.state == PaymentTransaction.State.CANCELLED else 1)
            return (
                {
                    "jsonrpc": "2.0",
                    "id": rpc_id,
                    "result": {
                        "create_time": int(tx.created_at.timestamp() * 1000),
                        "perform_time": int(tx.paid_at.timestamp() * 1000) if tx.paid_at else 0,
                        "cancel_time": 0,
                        "transaction": str(tx.id),
                        "state": state_code,
                        "reason": None,
                    },
                },
                200,
            )

        return self._error(rpc_id, -32601, "Method not found")
