from unittest.mock import patch

import pytest

from apps.audit.models import AuditLog
from apps.catalog.models import StockBatch
from apps.pos.models import CashShift, PosSale

from .conftest import auth_headers


@pytest.mark.django_db
def test_pos_requires_open_shift_and_rbac(api_client, staff_user, customer_user, product_fefo):
    res_cust = api_client.get("/api/v1/pos/shifts/current/", **auth_headers(customer_user))
    assert res_cust.status_code == 403

    res_no_shift = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "payments": [{"method": "cash", "amount": 20000, "tendered_amount": 20000}],
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert res_no_shift.status_code == 409


@pytest.mark.django_db
def test_pos_fefo_split_payment_idempotency_and_shift_close(api_client, staff_user, owner_user, product_fefo):
    b1, b2 = product_fefo._test_batches  # b1: qty=3 (exp+2), b2: qty=10 (exp+10)

    # Open shift with 100,000 opening cash
    open_res = api_client.post(
        "/api/v1/pos/shifts/open/",
        {"opening_cash": 100000},
        format="json",
        **auth_headers(staff_user),
    )
    assert open_res.status_code == 201
    shift_id = open_res.data["id"]

    # Double open blocked
    dup_open = api_client.post(
        "/api/v1/pos/shifts/open/",
        {"opening_cash": 50000},
        format="json",
        **auth_headers(staff_user),
    )
    assert dup_open.status_code == 409

    # Buy 5 units (100,000 so'm) split: 40,000 cash (tendered 50,000 -> change 10,000) + 60,000 card
    headers = {**auth_headers(staff_user), "HTTP_IDEMPOTENCY_KEY": "pos-idem-001"}
    sale_res = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 5}],
            "payments": [
                {"method": "cash", "amount": 40000, "tendered_amount": 50000},
                {"method": "card", "amount": 60000},
            ],
        },
        format="json",
        **headers,
    )
    assert sale_res.status_code == 201
    assert sale_res.data["code"].startswith("#POS-")
    assert sale_res.data["payment_method"] == "split"
    assert sale_res.data["change_amount"] == 10000
    assert sale_res.data["total"] == 100000

    # FEFO check: b1 depleted from 3 -> 0, b2 from 10 -> 8
    b1.refresh_from_db()
    b2.refresh_from_db()
    assert b1.quantity == 0
    assert b2.quantity == 8

    # Idempotency replay returns same sale (200) without re-deducting stock
    replay_res = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 5}],
            "payments": [
                {"method": "cash", "amount": 40000, "tendered_amount": 50000},
                {"method": "card", "amount": 60000},
            ],
        },
        format="json",
        **headers,
    )
    assert replay_res.status_code == 200
    assert replay_res.data["code"] == sale_res.data["code"]
    b2.refresh_from_db()
    assert b2.quantity == 8

    # Close shift: expected = 100,000 + 40,000 = 140,000; actual = 135,000 -> discrepancy = -5,000
    with patch("apps.notifications.dispatcher.dispatch_notification") as mock_notify:
        close_res = api_client.post(
            f"/api/v1/pos/shifts/{shift_id}/close/",
            {"actual_cash": 135000, "close_note": "Sanoqda 5000 kam"},
            format="json",
            **auth_headers(staff_user),
        )
        assert close_res.status_code == 200
        assert close_res.data["expected_cash"] == 140000
        assert close_res.data["actual_cash"] == 135000
        assert close_res.data["discrepancy"] == -5000
        assert close_res.data["card_sales_total"] == 60000


@pytest.mark.django_db
def test_pos_discount_cap_owner_pin_and_refund_restores_fefo(api_client, staff_user, owner_user, product_fefo):
    b1, b2 = product_fefo._test_batches  # b1: 3, b2: 10

    # Owner sets hashed POS PIN
    pin_res = api_client.post(
        "/api/v1/owner/pos-pin/",
        {"pin": "4321"},
        format="json",
        **auth_headers(owner_user),
    )
    assert pin_res.status_code == 200
    owner_user.refresh_from_db()
    assert owner_user.pos_pin_hash != "4321"
    assert owner_user.check_pos_pin("4321") is True

    # Staff opens shift
    open_res = api_client.post(
        "/api/v1/pos/shifts/open/",
        {"opening_cash": 50000},
        format="json",
        **auth_headers(staff_user),
    )
    assert open_res.status_code == 201

    # Staff discount 15% (>10% cap) without PIN -> 403
    blocked_res = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 4}],
            "payments": [{"method": "cash", "amount": 68000, "tendered_amount": 68000}],
            "discount_percent": 15,
            "override_reason": "VIP mijoz",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert blocked_res.status_code == 403

    # Staff discount 15% WITH wrong PIN -> 403
    wrong_pin_res = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 4}],
            "payments": [{"method": "cash", "amount": 68000, "tendered_amount": 68000}],
            "discount_percent": 15,
            "owner_pin": "9999",
            "override_reason": "VIP mijoz",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert wrong_pin_res.status_code == 403

    # Staff discount 15% WITH valid Owner PIN -> 201 + AuditLog
    ok_res = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 4}],
            "payments": [{"method": "cash", "amount": 68000, "tendered_amount": 70000}],
            "discount_percent": 15,
            "owner_pin": "4321",
            "override_reason": "Doimiy mijoz chegirmasi",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert ok_res.status_code == 201
    sale_code = ok_res.data["code"]
    assert ok_res.data["discount_amount"] == 12000
    assert ok_res.data["total"] == 68000
    assert AuditLog.objects.filter(action="pos_discount_override", entity_id=sale_code).exists()

    b1.refresh_from_db()
    b2.refresh_from_db()
    assert b1.quantity == 0
    assert b2.quantity == 9

    # Refund without Owner PIN -> 403 for staff
    bad_ref = api_client.post(
        f"/api/v1/pos/sales/{sale_code.replace('#', '%23')}/refund/",
        {"reason": "Mijoz qaytardi"},
        format="json",
        **auth_headers(staff_user),
    )
    assert bad_ref.status_code == 403

    # Refund WITH Owner PIN restores exact FEFO batches (b1 -> 3, b2 -> 10)
    ref_res = api_client.post(
        f"/api/v1/pos/sales/{sale_code.replace('#', '%23')}/refund/",
        {"reason": "Sifat bo'yicha qaytarish", "owner_pin": "4321"},
        format="json",
        **auth_headers(staff_user),
    )
    assert ref_res.status_code == 200
    assert ref_res.data["status"] == "refunded"
    b1.refresh_from_db()
    b2.refresh_from_db()
    assert b1.quantity == 3
    assert b2.quantity == 10
    assert AuditLog.objects.filter(action="pos_refund", entity_id=sale_code).exists()

    shift = CashShift.objects.get(id=open_res.data["id"])
    assert shift.cash_refunds_total == 68000
    assert shift.compute_expected_cash() == 50000
