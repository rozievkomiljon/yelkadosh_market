import pytest

from apps.audit.models import AuditLog
from apps.loyalty.models import CashbackTransaction
from apps.loyalty.services import get_cashback_balance

from .conftest import auth_headers


@pytest.mark.django_db
def test_promo_yelka10_and_cashback_earn_once_and_refund(
    api_client, customer_user, staff_user, product_fefo, pickup_slot, promo_yelka10
):
    # Validate promo YELKA10
    promo_res = api_client.post(
        "/api/v1/promos/validate/",
        {"code": "yelka10", "subtotal": 100000},
        format="json",
    )
    assert promo_res.status_code == 200
    assert promo_res.data["valid"] is True
    assert promo_res.data["discount_amount"] == 10000

    # Place order: 5 x 20,000 = 100,000 -> promo -10,000 = 90,000 -> spend 15,000 cashback = 75,000
    res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 5}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": customer_user.full_name,
            "customer_phone": customer_user.phone,
            "promo_code": "YELKA10",
            "use_cashback": True,
        },
        format="json",
        **auth_headers(customer_user),
    )
    assert res.status_code == 201
    assert res.data["subtotal"] == 100000
    assert res.data["promo_discount"] == 10000
    assert res.data["cashback_used"] == 15000
    assert res.data["total"] == 75000
    assert get_cashback_balance(customer_user) == 0

    code = res.data["code"].lstrip("#")
    for st in ("preparing", "ready", "completed"):
        tr_res = api_client.post(
            f"/api/v1/admin/orders/{code}/transition/",
            {"target_status": st},
            format="json",
            **auth_headers(staff_user),
        )
        assert tr_res.status_code == 200

    # 3% of 75,000 = 2,250 earned once
    assert tr_res.data["cashback_earned"] == 2250
    assert tr_res.data["payment_status"] == "paid"
    assert get_cashback_balance(customer_user) == 2250

    # Verify cashback refund on cancel
    res2 = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": customer_user.full_name,
            "customer_phone": customer_user.phone,
            "use_cashback": True,
        },
        format="json",
        **auth_headers(customer_user),
    )
    assert res2.data["cashback_used"] == 2250
    assert get_cashback_balance(customer_user) == 0

    code2 = res2.data["code"].lstrip("#")
    api_client.post(
        f"/api/v1/admin/orders/{code2}/transition/",
        {"target_status": "cancelled", "reason": "Test refund"},
        format="json",
        **auth_headers(staff_user),
    )
    assert get_cashback_balance(customer_user) == 2250


@pytest.mark.django_db
def test_append_only_ledger_and_audit_log_immutability(customer_user, owner_user):
    tx = CashbackTransaction.objects.filter(user=customer_user).first()
    assert tx is not None

    with pytest.raises(PermissionError):
        tx.amount = 999999
        tx.save()

    with pytest.raises(PermissionError):
        tx.delete()

    with pytest.raises(PermissionError):
        CashbackTransaction.objects.filter(pk=tx.pk).update(amount=0)

    with pytest.raises(PermissionError):
        CashbackTransaction.objects.filter(pk=tx.pk).delete()

    log = AuditLog.objects.create(
        actor=owner_user,
        actor_name=owner_user.full_name,
        actor_phone=owner_user.phone,
        action="test_action",
        entity_type="test",
        entity_id="1",
        old_value={"a": 1},
        new_value={"a": 2},
        reason="Test reason",
    )
    with pytest.raises(PermissionError):
        log.reason = "Tampered"
        log.save()

    with pytest.raises(PermissionError):
        log.delete()

    with pytest.raises(PermissionError):
        AuditLog.objects.filter(pk=log.pk).update(reason="Tampered")

    with pytest.raises(PermissionError):
        AuditLog.objects.filter(pk=log.pk).delete()


@pytest.mark.django_db
def test_audit_log_on_quick_discount_price_edit_and_stock_batch(
    api_client, owner_user, staff_user, product_fefo
):
    # Quick -25% discount
    disc = api_client.post(
        f"/api/v1/admin/products/{product_fefo.id}/quick-discount/",
        {"discount_percent": 25, "reason": "Tezkor tugaydigan partiya"},
        format="json",
        **auth_headers(owner_user),
    )
    assert disc.status_code == 200
    assert disc.data["is_flash_sale"] is True
    assert disc.data["discount_percent"] == 25

    # Price edit without reason -> 400
    bad_patch = api_client.patch(
        f"/api/v1/admin/products/{product_fefo.id}/",
        {"price": 21000},
        format="json",
        **auth_headers(owner_user),
    )
    assert bad_patch.status_code == 400

    # Price edit with reason -> 200 + audit
    good_patch = api_client.patch(
        f"/api/v1/admin/products/{product_fefo.id}/",
        {"price": 21000, "reason": "Bozor narxi yangilandi"},
        format="json",
        **auth_headers(owner_user),
    )
    assert good_patch.status_code == 200

    # Stock batch creation by staff -> 201 + audit
    batch_res = api_client.post(
        "/api/v1/admin/stock-batches/",
        {
            "product_id": product_fefo.id,
            "quantity": 20,
            "expiry_date": "2027-01-15",
            "cost_price": 12000,
            "reason": "Yangi yetkazib beruvchi partiyasi",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert batch_res.status_code == 201

    logs = api_client.get("/api/v1/admin/audit-logs/", **auth_headers(owner_user))
    assert logs.status_code == 200
    actions = {row["action"] for row in logs.data["results"]}
    assert {"product_quick_discount", "product_update", "stock_batch_added"}.issubset(actions)
