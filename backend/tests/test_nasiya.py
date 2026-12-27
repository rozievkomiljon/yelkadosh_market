from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.nasiya.models import CreditAccount, CreditTransaction
from apps.notifications.tasks import scan_nasiya_due_task
from apps.pos.models import CashShift

from .conftest import auth_headers


@pytest.mark.django_db
def test_nasiya_ledger_append_only_and_credit_limit_override(api_client, staff_user, owner_user, product_fefo):
    # Owner sets PIN
    owner_user.set_pos_pin("5555")
    owner_user.save(update_fields=["pos_pin_hash"])

    # Create credit account with 50,000 limit
    acc_res = api_client.post(
        "/api/v1/admin/nasiya/accounts/",
        {
            "customer_name": "Akmal Tojiyev",
            "phone": "90 777 00 11",
            "credit_limit": 50000,
            "due_days": 10,
            "telegram_chat_id": 7770011,
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert acc_res.status_code == 201
    acc_id = acc_res.data["id"]

    # Staff opens POS shift
    shift_res = api_client.post(
        "/api/v1/pos/shifts/open/",
        {"opening_cash": 100000},
        format="json",
        **auth_headers(staff_user),
    )
    shift_id = shift_res.data["id"]

    # Attempt 60,000 nasiya (>50,000 limit) without owner PIN -> 409
    blocked = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 3}],  # 3 * 20,000 = 60,000
            "payments": [{"method": "nasiya", "amount": 60000}],
            "credit_account_id": acc_id,
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert blocked.status_code == 409

    # Retry WITH owner PIN -> succeeds, logs AuditLog, sets next_due_date
    ok = api_client.post(
        "/api/v1/pos/sales/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 3}],
            "payments": [{"method": "nasiya", "amount": 60000}],
            "credit_account_id": acc_id,
            "owner_pin": "5555",
            "override_reason": "Qo'shni mijoz, 2 kunda beradi",
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert ok.status_code == 201
    assert AuditLog.objects.filter(action="nasiya_limit_override", entity_id=str(acc_id)).exists()

    acc = CreditAccount.objects.get(pk=acc_id)
    assert acc.balance == 60000
    assert acc.next_due_date == timezone.localdate() + timedelta(days=10)

    # Append-only guard on CreditTransaction
    tx = CreditTransaction.objects.get(account=acc)
    with pytest.raises(PermissionError):
        tx.note = "tampered"
        tx.save()
    with pytest.raises(PermissionError):
        tx.delete()
    with pytest.raises(PermissionError):
        CreditTransaction.objects.filter(account=acc).update(note="tampered")

    # Partial cash repayment adds to active shift expected_cash
    rep_headers = {**auth_headers(staff_user), "HTTP_IDEMPOTENCY_KEY": "rep-001"}
    rep1 = api_client.post(
        f"/api/v1/admin/nasiya/accounts/{acc_id}/repay/",
        {"amount": 25000, "payment_method": "cash", "note": "Qisman to'lov"},
        format="json",
        **rep_headers,
    )
    assert rep1.status_code == 201
    assert rep1.data["account"]["balance"] == 35000

    # Idempotent replay does NOT double-repay
    rep1_dup = api_client.post(
        f"/api/v1/admin/nasiya/accounts/{acc_id}/repay/",
        {"amount": 25000, "payment_method": "cash", "note": "Qisman to'lov"},
        format="json",
        **rep_headers,
    )
    assert rep1_dup.status_code == 200
    assert rep1_dup.data["account"]["balance"] == 35000

    shift = CashShift.objects.get(pk=shift_id)
    assert shift.cash_repayments_total == 25000
    assert shift.compute_expected_cash() == 125000

    # Over-repayment blocked with 409
    over = api_client.post(
        f"/api/v1/admin/nasiya/accounts/{acc_id}/repay/",
        {"amount": 40000, "payment_method": "card"},
        format="json",
        **auth_headers(staff_user),
    )
    assert over.status_code == 409

    # Full repayment clears balance and next_due_date
    rep2 = api_client.post(
        f"/api/v1/admin/nasiya/accounts/{acc_id}/repay/",
        {"amount": 35000, "payment_method": "card"},
        format="json",
        **auth_headers(staff_user),
    )
    assert rep2.status_code == 201
    assert rep2.data["account"]["balance"] == 0
    assert rep2.data["account"]["next_due_date"] is None


@pytest.mark.django_db
def test_nasiya_daily_reminder_task():
    today = timezone.localdate()
    CreditAccount.objects.create(
        customer_name="Overdue User",
        phone="+998901110001",
        balance=80000,
        next_due_date=today - timedelta(days=3),
        telegram_chat_id=123456,
    )
    CreditAccount.objects.create(
        customer_name="Soon User",
        phone="+998901110002",
        balance=40000,
        next_due_date=today + timedelta(days=2),
        telegram_chat_id=None,
    )
    CreditAccount.objects.create(
        customer_name="Far User",
        phone="+998901110003",
        balance=30000,
        next_due_date=today + timedelta(days=10),
    )

    with patch("apps.notifications.tasks._post_to_bot", return_value={"status": "sent"}) as mock_post:
        res = scan_nasiya_due_task()
        assert res["flagged_count"] == 2
        assert res["overdue_count"] == 1
        assert res["due_soon_count"] == 1
        assert res["customer_reminders_sent"] == 1
        events = [call.args[0] for call in mock_post.call_args_list]
        assert events == ["nasiya_digest", "nasiya_reminder"]
