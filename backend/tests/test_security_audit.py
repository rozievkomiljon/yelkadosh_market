import io

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.accounts.models import User
from apps.analytics.services import export_finance_pnl_csv, get_finance_pnl
from apps.catalog.models import Product, StockBatch
from apps.orders.services import create_order
from apps.pos.services import PIN_MAX_FAILED_ATTEMPTS, open_cash_shift

from .conftest import auth_headers


@pytest.mark.django_db
def test_order_idor_blocks_other_customer(api_client, customer_user, product_fefo, pickup_slot):
    other = User.objects.create_user(
        phone="+998909998877",
        password="Other123!",
        full_name="Other Buyer",
        role=User.Role.CUSTOMER,
        is_verified=True,
    )
    order, _ = create_order(
        items=[{"product_id": product_fefo.id, "quantity": 1}],
        pickup_slot_id=pickup_slot.id,
        customer_name="Private Customer",
        customer_phone=other.phone,
        user=other,
    )
    clean_code = order.code.replace("#", "%23")

    # Guessing order code without token as another customer -> 403
    assert api_client.get(f"/api/v1/orders/{clean_code}/", **auth_headers(customer_user)).status_code == 403
    assert api_client.post(f"/api/v1/orders/{clean_code}/reorder/", **auth_headers(customer_user)).status_code == 403

    # Anonymous with wrong token -> 403
    assert api_client.get(f"/api/v1/orders/{clean_code}/?token=wrong").status_code == 403

    # Valid owner or valid signed token -> 200
    assert api_client.get(f"/api/v1/orders/{clean_code}/", **auth_headers(other)).status_code == 200
    assert api_client.get(f"/api/v1/orders/{clean_code}/?token={order.tracking_token}").status_code == 200


@pytest.mark.django_db
def test_pos_pin_brute_force_lockout(api_client, staff_user, owner_user, product_fefo):
    cache.clear()
    owner_user.set_pos_pin("4321")
    owner_user.save(update_fields=["pos_pin_hash"])
    open_cash_shift(cashier=staff_user, opening_cash=50000)

    for _ in range(PIN_MAX_FAILED_ATTEMPTS):
        res = api_client.post(
            "/api/v1/pos/sales/",
            {
                "items": [{"product_id": product_fefo.id, "quantity": 1}],
                "payments": [{"method": "cash", "amount": 16000, "tendered_amount": 16000}],
                "discount_percent": 20,
                "owner_pin": "0000",
                "override_reason": "Test brute",
            },
            format="json",
            **auth_headers(staff_user),
        )
        assert res.status_code == 403

    # Even the CORRECT PIN is blocked with 429 during lockout
    locked = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "payments": [{"method": "cash", "amount": 16000, "tendered_amount": 16000}],
            "discount_percent": 20,
            "owner_pin": "4321",
            "override_reason": "Locked check",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert locked.status_code == 429
    cache.clear()


@pytest.mark.django_db
def test_csv_formula_injection_neutralized_and_upload_safety(api_client, owner_user, category):
    evil = Product.objects.create(
        slug="formula-item",
        category=category,
        name_uz="=SUM(A1:A10)",
        name_ru="+cmd|' /C calc'!A0",
        unit="dona",
        price=10000,
    )
    StockBatch.objects.create(
        product=evil, quantity=5, expiry_date=timezone.localdate(), cost_price=5000
    )

    pnl = get_finance_pnl("today")
    csv_bytes = export_finance_pnl_csv(pnl)
    assert b"'=SUM(A1:A10)" in csv_bytes

    # Corrupted xlsx rejected cleanly with 400
    bad_xlsx = api_client.post(
        "/api/v1/admin/catalog/import/?mode=dry_run",
        {
            "file": SimpleUploadedFile(
                "evil.xlsx",
                b"not-a-real-zip-file",
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        format="multipart",
        **auth_headers(owner_user),
    )
    assert bad_xlsx.status_code == 400

    # Oversized file (>5 MB) rejected cleanly with 400
    oversized = api_client.post(
        "/api/v1/admin/catalog/import/?mode=dry_run",
        {
            "file": SimpleUploadedFile("big.csv", b"a" * (5 * 1024 * 1024 + 10), content_type="text/csv")
        },
        format="multipart",
        **auth_headers(owner_user),
    )
    assert oversized.status_code == 400


@pytest.mark.django_db
def test_malformed_pagination_params_and_security_settings(api_client, customer_user):
    res = api_client.get("/api/v1/me/cashback/?page=abc&page_size=xyz", **auth_headers(customer_user))
    assert res.status_code == 200
    assert res.data["page"] == 1
    assert res.data["page_size"] == 20

    from django.conf import settings

    rates = settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]
    for scope in ("anon", "user", "auth_login", "otp_request", "otp_verify", "promo_validate", "order_create", "payment_webhook"):
        assert scope in rates
