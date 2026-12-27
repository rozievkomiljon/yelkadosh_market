import pytest

from apps.nasiya.models import CreditAccount
from apps.pos.services import create_pos_sale, open_cash_shift

INTERNAL_KEY = "ci-test-internal-key"


@pytest.mark.django_db
def test_internal_bot_owner_endpoints_and_order_draft(api_client, settings, owner_user, staff_user, product_fefo, pickup_slot):
    settings.INTERNAL_SERVICE_KEY = INTERNAL_KEY
    settings.OWNER_TELEGRAM_IDS = [999001]

    # Seed shift + POS sale + nasiya debt
    open_cash_shift(cashier=staff_user, opening_cash=50000)
    create_pos_sale(
        cashier=staff_user,
        items=[{"product_id": product_fefo.id, "quantity": 1}],
        payments=[{"method": "cash", "amount": 20000, "tendered_amount": 20000}],
    )
    CreditAccount.objects.create(
        customer_name="Qarzdor Mijoz",
        phone="+998905551100",
        balance=75000,
    )

    bad_headers = {"HTTP_X_INTERNAL_SERVICE_KEY": "wrong", "HTTP_X_TELEGRAM_USER_ID": "999001"}
    assert api_client.get("/api/v1/internal/bot/owner/shift/", **bad_headers).status_code == 403

    non_owner_headers = {"HTTP_X_INTERNAL_SERVICE_KEY": INTERNAL_KEY, "HTTP_X_TELEGRAM_USER_ID": "555555"}
    assert api_client.get("/api/v1/internal/bot/owner/profit/", **non_owner_headers).status_code == 403

    ok_headers = {"HTTP_X_INTERNAL_SERVICE_KEY": INTERNAL_KEY, "HTTP_X_TELEGRAM_USER_ID": "999001"}
    shift_res = api_client.get("/api/v1/internal/bot/owner/shift/", **ok_headers)
    assert shift_res.status_code == 200
    assert len(shift_res.data["open_shifts"]) == 1

    nasiya_res = api_client.get("/api/v1/internal/bot/owner/nasiya/", **ok_headers)
    assert nasiya_res.status_code == 200
    assert nasiya_res.data["total_active_debt"] == 75000

    profit_res = api_client.get("/api/v1/internal/bot/owner/profit/", **ok_headers)
    assert profit_res.status_code == 200
    assert profit_res.data["summary"]["pos_revenue"] == 20000
    assert profit_res.data["summary"]["gross_profit"] == 7000

    # Create Click & Collect draft order via bot internal endpoint
    draft_res = api_client.post(
        "/api/v1/internal/bot/orders/draft/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "customer_name": "TG Mijoz",
            "customer_phone": "+998901234455",
            "idempotency_key": "tg-draft-test-1",
        },
        format="json",
        **{"HTTP_X_INTERNAL_SERVICE_KEY": INTERNAL_KEY, "HTTP_X_TELEGRAM_USER_ID": "123456"},
    )
    assert draft_res.status_code == 201
    assert draft_res.data["code"].startswith("#YM-")
    assert draft_res.data["total"] == 20000
