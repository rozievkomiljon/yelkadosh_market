import base64
import hashlib
import json
from unittest.mock import patch

import pytest

from apps.orders.models import Order
from apps.orders.services import create_order
from apps.payments.adapters.sandbox import SandboxAdapter
from apps.payments.models import PaymentTransaction


def _make_online_order(product, slot):
    order, _ = create_order(
        items=[{"product_id": product.id, "quantity": 2}],
        pickup_slot_id=slot.id,
        customer_name="Ali",
        customer_phone="+998901231212",
        payment_method=Order.PaymentMethod.ONLINE,
    )
    return order


@pytest.mark.django_db
def test_click_prepare_complete_signature_and_idempotency(api_client, settings, product_fefo, pickup_slot):
    settings.ONLINE_PAYMENTS_ENABLED = True
    settings.CLICK_SECRET_KEY = "click-test-secret"
    settings.CLICK_SERVICE_ID = "12345"
    settings.CLICK_MERCHANT_ID = "999"
    settings.PAYMENT_AUTO_PREPARE = True
    order = _make_online_order(product_fefo, pickup_slot)  # 40,000 so'm

    def sign(click_trans_id, action, prepare_id="", sign_time="2026-12-27 10:00:00"):
        raw = "".join(
            [
                click_trans_id,
                "12345",
                "click-test-secret",
                order.code.lstrip("#"),
                prepare_id if action == "1" else "",
                str(order.total),
                action,
                sign_time,
            ]
        )
        return hashlib.md5(raw.encode()).hexdigest()

    # Invalid signature rejected
    bad = api_client.post(
        "/api/v1/payments/click/webhook/",
        {
            "click_trans_id": "C100",
            "service_id": "12345",
            "merchant_trans_id": order.code.lstrip("#"),
            "amount": order.total,
            "action": 0,
            "sign_time": "2026-12-27 10:00:00",
            "sign_string": "bad-sig",
        },
        format="json",
    )
    assert bad.status_code == 200
    assert bad.data["error"] == -1

    # Prepare (action=0)
    prep = api_client.post(
        "/api/v1/payments/click/webhook/",
        {
            "click_trans_id": "C100",
            "service_id": "12345",
            "merchant_trans_id": order.code.lstrip("#"),
            "amount": order.total,
            "action": 0,
            "sign_time": "2026-12-27 10:00:00",
            "sign_string": sign("C100", "0"),
        },
        format="json",
    )
    assert prep.data["error"] == 0
    prep_id = prep.data["merchant_prepare_id"]

    # Complete (action=1) -> marks order PAID & PREPARING + notifies once
    with patch("apps.notifications.dispatcher.dispatch_notification") as mock_notify:
        comp = api_client.post(
            "/api/v1/payments/click/webhook/",
            {
                "click_trans_id": "C100",
                "service_id": "12345",
                "merchant_trans_id": order.code.lstrip("#"),
                "merchant_prepare_id": prep_id,
                "amount": order.total,
                "action": 1,
                "error": 0,
                "sign_time": "2026-12-27 10:00:00",
                "sign_string": sign("C100", "1", prep_id),
            },
            format="json",
        )
        assert comp.data["error"] == 0

        # Duplicate Complete is strictly idempotent
        comp_dup = api_client.post(
            "/api/v1/payments/click/webhook/",
            {
                "click_trans_id": "C100",
                "service_id": "12345",
                "merchant_trans_id": order.code.lstrip("#"),
                "merchant_prepare_id": prep_id,
                "amount": order.total,
                "action": 1,
                "error": 0,
                "sign_time": "2026-12-27 10:00:00",
                "sign_string": sign("C100", "1", prep_id),
            },
            format="json",
        )
        assert comp_dup.data["error"] == 0

    order.refresh_from_db()
    assert order.payment_status == Order.PaymentStatus.PAID
    assert order.status == Order.Status.PREPARING
    assert PaymentTransaction.objects.filter(provider="click", external_id="C100", state="paid").count() == 1


@pytest.mark.django_db
def test_payme_jsonrpc_lifecycle(api_client, settings, product_fefo, pickup_slot):
    settings.ONLINE_PAYMENTS_ENABLED = True
    settings.PAYME_MERCHANT_KEY = "payme-secret"
    settings.PAYME_MERCHANT_ID = "m123"
    order = _make_online_order(product_fefo, pickup_slot)  # 40,000 so'm -> 4,000,000 tiyin
    auth = "Basic " + base64.b64encode(b"Paycom:payme-secret").decode()

    # Unauthorized fails with -32504
    unauth = api_client.post(
        "/api/v1/payments/payme/webhook/",
        {"id": 1, "method": "CheckPerformTransaction", "params": {"amount": 4000000}},
        format="json",
    )
    assert unauth.data["error"]["code"] == -32504

    # CheckPerformTransaction
    chk = api_client.post(
        "/api/v1/payments/payme/webhook/",
        {
            "id": 2,
            "method": "CheckPerformTransaction",
            "params": {"amount": order.total * 100, "account": {"order_code": order.code.lstrip("#")}},
        },
        format="json",
        HTTP_AUTHORIZATION=auth,
    )
    assert chk.data["result"]["allow"] is True

    # CreateTransaction
    crt = api_client.post(
        "/api/v1/payments/payme/webhook/",
        {
            "id": 3,
            "method": "CreateTransaction",
            "params": {"id": "PM-1", "amount": order.total * 100, "account": {"order_code": order.code.lstrip("#")}},
        },
        format="json",
        HTTP_AUTHORIZATION=auth,
    )
    assert crt.data["result"]["state"] == 1

    # PerformTransaction
    perf = api_client.post(
        "/api/v1/payments/payme/webhook/",
        {"id": 4, "method": "PerformTransaction", "params": {"id": "PM-1"}},
        format="json",
        HTTP_AUTHORIZATION=auth,
    )
    assert perf.data["result"]["state"] == 2
    order.refresh_from_db()
    assert order.payment_status == Order.PaymentStatus.PAID
    assert order.status == Order.Status.PREPARING


@pytest.mark.django_db
def test_sandbox_webhook_gate_and_signature(api_client, settings, product_fefo, pickup_slot):
    settings.ONLINE_PAYMENTS_ENABLED = True
    order = _make_online_order(product_fefo, pickup_slot)
    payload = {"order_code": order.code, "external_id": "SBX-1", "amount": order.total}
    body = json.dumps(payload).encode("utf-8")

    # Disabled by default -> 403
    settings.PAYMENT_SANDBOX = False
    disabled = api_client.post(
        "/api/v1/payments/sandbox/webhook/",
        data=body,
        content_type="application/json",
    )
    assert disabled.status_code == 403

    # Enabled with valid HMAC -> 200 and idempotent replay
    settings.PAYMENT_SANDBOX = True
    settings.PAYMENT_SANDBOX_SECRET = "sbx-secret"
    sig = SandboxAdapter.sign_body(body, "sbx-secret")

    ok = api_client.post(
        "/api/v1/payments/sandbox/webhook/",
        data=body,
        content_type="application/json",
        HTTP_X_SANDBOX_SIGNATURE=sig,
    )
    assert ok.status_code == 200
    assert ok.data["changed"] is True
    assert ok.data["payment_status"] == "paid"

    replay = api_client.post(
        "/api/v1/payments/sandbox/webhook/",
        data=body,
        content_type="application/json",
        HTTP_X_SANDBOX_SIGNATURE=sig,
    )
    assert replay.status_code == 200
    assert replay.data["changed"] is False
