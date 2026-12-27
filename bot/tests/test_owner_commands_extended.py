from app.handlers.owner import format_nasiya_report, format_profit_report, format_shift_report
from app.notifier import format_nasiya_digest, format_nasiya_reminder, format_nightly_digest, format_owner_alert


def test_format_shift_nasiya_profit_reports():
    shift_txt = format_shift_report(
        {
            "open_shifts": [
                {
                    "id": 1,
                    "cashier_name": "Aziza",
                    "expected_cash": 150000,
                    "card_sales_total": 80000,
                    "nasiya_sales_total": 20000,
                }
            ],
            "closed_today": [{"id": 2, "cashier_name": "Bek", "discrepancy": -5000}],
        }
    )
    assert "Aziza" in shift_txt
    assert "150 000" in shift_txt
    assert "-5 000" in shift_txt

    nasiya_txt = format_nasiya_report(
        {
            "total_active_debt": 250000,
            "overdue": [{"customer_name": "Ali", "phone": "+99890", "balance": 100000, "status": "overdue", "next_due_date": "2026-12-20"}],
            "due_soon": [],
        }
    )
    assert "250 000" in nasiya_txt
    assert "Ali" in nasiya_txt

    profit_txt = format_profit_report(
        {
            "start_date": "2026-12-27",
            "summary": {
                "total_revenue": 500000,
                "pos_revenue": 300000,
                "click_collect_revenue": 200000,
                "cogs": 350000,
                "gross_profit": 150000,
                "margin_percent": 30.0,
                "refunds_count": 1,
                "shift_discrepancy_net": 0,
            },
        }
    )
    assert "150 000" in profit_txt
    assert "30.0%" in profit_txt


def test_notifier_new_events_and_upgraded_nightly_digest():
    nightly = format_nightly_digest(
        {
            "date": "2026-12-27",
            "revenue": 500000,
            "pos_revenue": 300000,
            "click_collect_revenue": 200000,
            "gross_profit": 150000,
            "margin_percent": 30.0,
            "nasiya_issued_today": 50000,
            "nasiya_collected_today": 25000,
            "shift_discrepancy_count": 1,
            "shift_discrepancy_net": -3000,
            "refunds_count": 2,
            "orders_count": 10,
            "completed_count": 8,
            "cancelled_count": 1,
            "cashback_issued": 12000,
            "low_stock_count": 2,
        }
    )
    assert "POS: 300 000" in nightly
    assert "Yalpi foyda" in nightly
    assert "150 000" in nightly
    assert "Nasiya:" in nightly
    assert "Kassa farqi:" in nightly

    nd = format_nasiya_digest(
        {"date": "2026-12-27", "total_active_debt": 120000, "overdue": [{"customer_name": "Vali", "balance": 120000, "status": "overdue", "next_due_date": "2026-12-25"}], "due_soon": []}
    )
    assert "Vali" in nd
    nr = format_nasiya_reminder({"customer_name": "Vali", "balance": 120000, "next_due_date": "2026-12-25"})
    assert "120 000" in nr
    alert = format_owner_alert({"alert_type": "pos_discount_override", "title": "Override", "discount_percent": 15})
    assert "15%" in alert
