from datetime import time, timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.nasiya.models import CreditAccount, CreditTransaction
from apps.orders.models import Order, PickupSlot

from .conftest import auth_headers


@pytest.mark.django_db
def test_online_payments_disabled_and_default_cash_pickup(api_client, settings, product_fefo, pickup_slot):
    settings.ONLINE_PAYMENTS_ENABLED = False

    # Online order rejected when ONLINE_PAYMENTS_ENABLED=False
    bad = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Ali",
            "customer_phone": "+998901234567",
            "payment_method": "online",
        },
        format="json",
    )
    assert bad.status_code == 400

    # Default cash order succeeds with pickup_date defaulting to today
    ok = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Ali",
            "customer_phone": "+998901234567",
        },
        format="json",
    )
    assert ok.status_code == 201
    assert ok.data["payment_method"] == "cash"
    assert ok.data["pickup_date"] == timezone.localdate().isoformat()
    assert ok.data["pickup_start_time"] == "08:00"
    assert ok.data["pickup_end_time"] == "23:00"

    # Payment initiation endpoint blocked with 403
    init_res = api_client.post(
        f"/api/v1/payments/orders/{ok.data['code'].replace('#', '%23')}/initiate/",
        {"tracking_token": ok.data["tracking_token"]},
        format="json",
    )
    assert init_res.status_code == 403


@pytest.mark.django_db
def test_admin_orders_pickup_date_sorting_and_filters(api_client, staff_user, product_fefo):
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)

    slot_early = PickupSlot.objects.create(
        code="slot_09", label_uz="09:00–10:00", label_ru="09:00–10:00",
        start_time=time(9, 0), end_time=time(10, 0), max_orders=10,
    )
    slot_late = PickupSlot.objects.create(
        code="slot_18", label_uz="18:00–19:00", label_ru="18:00–19:00",
        start_time=time(18, 0), end_time=time(19, 0), max_orders=10,
    )

    # Create late-today, tomorrow, and early-today orders
    r_late = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": slot_late.id,
            "pickup_date": today.isoformat(),
            "customer_name": "Late",
            "customer_phone": "+998901111111",
            "payment_method": "cash",
        },
        format="json",
    )
    r_tmr = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": slot_early.id,
            "pickup_date": tomorrow.isoformat(),
            "customer_name": "Tomorrow",
            "customer_phone": "+998902222222",
            "payment_method": "nasiya",
        },
        format="json",
    )
    r_early = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": slot_early.id,
            "pickup_date": today.isoformat(),
            "customer_name": "Early",
            "customer_phone": "+998903333333",
            "payment_method": "cash",
        },
        format="json",
    )
    assert r_late.status_code == 201 and r_tmr.status_code == 201 and r_early.status_code == 201

    # Slot capacity is scoped by pickup_date
    slots_today = api_client.get(f"/api/v1/pickup-slots/?date={today.isoformat()}").data
    early_today = next(s for s in slots_today if s["id"] == slot_early.id)
    assert early_today["current_orders"] == 1

    # Admin sorting: early-today -> late-today -> tomorrow
    res_all = api_client.get("/api/v1/admin/orders/", **auth_headers(staff_user))
    assert res_all.status_code == 200
    codes = [o["code"] for o in res_all.data["results"]]
    assert codes == [r_early.data["code"], r_late.data["code"], r_tmr.data["code"]]

    # Filters work
    res_tmr = api_client.get("/api/v1/admin/orders/?date=tomorrow", **auth_headers(staff_user))
    assert [o["code"] for o in res_tmr.data["results"]] == [r_tmr.data["code"]]

    res_nasiya = api_client.get("/api/v1/admin/orders/?payment_method=nasiya", **auth_headers(staff_user))
    assert [o["code"] for o in res_nasiya.data["results"]] == [r_tmr.data["code"]]


@pytest.mark.django_db
def test_order_handover_settled_as_nasiya_with_credit_limit_and_audit(
    api_client, staff_user, owner_user, product_fefo, pickup_slot
):
    owner_user.set_pos_pin("7777")
    owner_user.save(update_fields=["pos_pin_hash"])

    acc = CreditAccount.objects.create(
        customer_name="Dilshod",
        phone="+998904445566",
        credit_limit=30000,
        balance=0,
    )

    order_res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 2}],  # 40,000 so'm (> 30,000 limit)
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Dilshod",
            "customer_phone": "+998904445566",
            "payment_method": "cash",
        },
        format="json",
    )
    code_url = order_res.data["code"].replace("#", "%23")

    # Move received -> preparing -> ready
    assert api_client.post(
        f"/api/v1/admin/orders/{code_url}/transition/",
        {"target_status": "preparing"}, format="json", **auth_headers(staff_user)
    ).status_code == 200
    assert api_client.post(
        f"/api/v1/admin/orders/{code_url}/transition/",
        {"target_status": "ready"}, format="json", **auth_headers(staff_user)
    ).status_code == 200

    # Handover as Nasiya over credit limit WITHOUT PIN -> 409
    blocked = api_client.post(
        f"/api/v1/admin/orders/{code_url}/transition/",
        {"target_status": "completed", "settlement_method": "nasiya", "credit_account_id": acc.id},
        format="json",
        **auth_headers(staff_user),
    )
    assert blocked.status_code == 409

    # Handover as Nasiya WITH Owner PIN -> 200 + CreditTransaction + AuditLog
    ok = api_client.post(
        f"/api/v1/admin/orders/{code_url}/transition/",
        {
            "target_status": "completed",
            "settlement_method": "nasiya",
            "credit_account_id": acc.id,
            "owner_pin": "7777",
            "reason": "Doimiy mijoz nasiyaga oldi",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert ok.status_code == 200
    assert ok.data["payment_method"] == "nasiya"
    assert ok.data["credit_account"] == acc.id

    acc.refresh_from_db()
    assert acc.balance == 40000
    assert CreditTransaction.objects.filter(account=acc, order__code=order_res.data["code"]).exists()
    assert AuditLog.objects.filter(action="order_settled_nasiya", entity_id=order_res.data["code"]).exists()
