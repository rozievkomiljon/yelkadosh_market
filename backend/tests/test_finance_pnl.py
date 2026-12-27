import pytest

from apps.orders.services import create_order
from apps.pos.services import close_cash_shift, create_pos_sale, open_cash_shift

from .conftest import auth_headers


@pytest.mark.django_db
def test_finance_pnl_true_cogs_dead_stock_export_and_rbac(
    api_client, owner_user, staff_user, customer_user, product_fefo, product_low, pickup_slot
):
    # RBAC: staff & customer denied
    assert api_client.get("/api/v1/admin/finance/pnl/", **auth_headers(staff_user)).status_code == 403
    assert api_client.get("/api/v1/admin/finance/pnl/", **auth_headers(customer_user)).status_code == 403

    # product_fefo: b1 qty=3 cost=13,000; b2 qty=10 cost=14,000; price=20,000
    # Click & Collect sells 2 units -> rev = 40,000; COGS = 2 * 13,000 = 26,000
    create_order(
        items=[{"product_id": product_fefo.id, "quantity": 2}],
        pickup_slot_id=pickup_slot.id,
        customer_name="Ali",
        customer_phone="+998901234567",
    )

    # POS sells 2 units -> takes 1 from b1 (13,000) + 1 from b2 (14,000) -> COGS = 27,000; rev = 40,000
    shift = open_cash_shift(cashier=staff_user, opening_cash=50000)
    create_pos_sale(
        cashier=staff_user,
        items=[{"product_id": product_fefo.id, "quantity": 2}],
        payments=[{"method": "cash", "amount": 40000, "tendered_amount": 40000}],
    )
    close_cash_shift(shift_id=shift.id, actual_cash=87000, actor=staff_user, close_note="Kamomad")

    res = api_client.get("/api/v1/admin/finance/pnl/?range=today", **auth_headers(owner_user))
    assert res.status_code == 200
    s = res.data["summary"]
    assert s["click_collect_revenue"] == 40000
    assert s["pos_revenue"] == 40000
    assert s["total_revenue"] == 80000
    assert s["cogs"] == 53000
    assert s["gross_profit"] == 27000
    assert s["margin_percent"] == 33.8
    assert s["shift_discrepancy_net"] == -3000
    assert s["shift_discrepancy_count"] == 1

    # Dead stock: product_low has 2 qty and 0 sales; product_fefo was sold so excluded
    dead_ids = [item["product_id"] for item in res.data["dead_stock"]]
    assert product_low.id in dead_ids
    assert product_fefo.id not in dead_ids

    # CSV export
    csv_res = api_client.get("/api/v1/admin/finance/export/?range=today&fmt=csv", **auth_headers(owner_user))
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res["Content-Type"]
    assert b"Yelkadosh Market" in csv_res.content

    # XLSX export
    xlsx_res = api_client.get("/api/v1/admin/finance/export/?range=today&fmt=xlsx", **auth_headers(owner_user))
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res["Content-Type"]
    assert len(xlsx_res.content) > 500
