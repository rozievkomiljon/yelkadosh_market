import csv
import io
from collections import defaultdict
from datetime import date, timedelta

from django.conf import settings
from django.db.models import F, Sum
from django.utils import timezone
from openpyxl import Workbook

from apps.catalog.models import Product, StockBatch
from apps.catalog.services import annotate_products_queryset
from apps.loyalty.models import CashbackTransaction
from apps.nasiya.models import CreditAccount, CreditTransaction
from apps.orders.models import Order, OrderItem, OrderItemBatch
from apps.pos.models import CashShift, PosSale, PosSaleBatch, PosSaleItem


def get_alerts_data() -> dict:
    today = timezone.localdate()
    low_threshold = int(getattr(settings, "LOW_STOCK_THRESHOLD", 5))
    expiring_days = int(getattr(settings, "EXPIRING_SOON_DAYS", 3))
    expiring_limit = today + timedelta(days=expiring_days)

    products = list(
        annotate_products_queryset(
            Product.objects.filter(is_active=True).select_related("category")
        )
    )
    low_stock = []
    for p in products:
        qty = p.available_stock
        if qty <= low_threshold:
            low_stock.append(
                {
                    "product_id": p.id,
                    "slug": p.slug,
                    "name_uz": p.name_uz,
                    "name_ru": p.name_ru,
                    "category_name_uz": p.category.name_uz,
                    "unit": p.unit,
                    "price": p.price,
                    "available_stock": qty,
                    "stock_status": p.stock_status,
                }
            )
    low_stock.sort(key=lambda item: item["available_stock"])

    expiring_batches = (
        StockBatch.objects.filter(
            quantity__gt=0,
            expiry_date__gte=today,
            expiry_date__lte=expiring_limit,
            product__is_active=True,
        )
        .select_related("product")
        .order_by("expiry_date", "id")
    )
    expiring_soon = []
    for batch in expiring_batches:
        days_left = (batch.expiry_date - today).days
        expiring_soon.append(
            {
                "batch_id": batch.id,
                "product_id": batch.product_id,
                "slug": batch.product.slug,
                "name_uz": batch.product.name_uz,
                "name_ru": batch.product.name_ru,
                "unit": batch.product.unit,
                "price": batch.product.price,
                "old_price": batch.product.old_price,
                "quantity": batch.quantity,
                "expiry_date": batch.expiry_date.isoformat(),
                "days_left": days_left,
            }
        )

    return {"low_stock": low_stock, "expiring_soon": expiring_soon}


def _resolve_date_range(range_key: str = "today", start_str: str | None = None, end_str: str | None = None) -> tuple[date, date, str]:
    today = timezone.localdate()
    clean = (range_key or "today").strip().lower()
    if start_str and end_str:
        try:
            s_dt = date.fromisoformat(start_str)
            e_dt = date.fromisoformat(end_str)
            if s_dt <= e_dt:
                return s_dt, e_dt, "custom"
        except ValueError:
            pass
    if clean == "7d":
        return today - timedelta(days=6), today, "7d"
    if clean == "30d":
        return today - timedelta(days=29), today, "30d"
    return today, today, "today"


def get_top_products(limit: int = 5, days: int | None = None, start_date: date | None = None, end_date: date | None = None) -> list[dict]:
    if start_date is None or end_date is None:
        end_date = timezone.localdate()
        start_date = end_date - timedelta(days=max(days - 1, 0)) if days is not None else date(2000, 1, 1)

    combined: dict[int | str, dict] = {}

    order_qs = (
        OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
        .filter(order__created_at__date__gte=start_date, order__created_at__date__lte=end_date)
        .values("product_id", "product_name_uz", "product_name_ru")
        .annotate(qty_sold=Sum("quantity"), revenue=Sum("line_total"))
    )
    for row in order_qs:
        key = row["product_id"] or row["product_name_uz"]
        entry = combined.setdefault(
            key,
            {
                "product_id": row["product_id"],
                "name_uz": row["product_name_uz"],
                "name_ru": row["product_name_ru"],
                "qty_sold": 0,
                "revenue": 0,
            },
        )
        entry["qty_sold"] += int(row["qty_sold"] or 0)
        entry["revenue"] += int(row["revenue"] or 0)

    pos_qs = (
        PosSaleItem.objects.exclude(sale__status=PosSale.Status.REFUNDED)
        .filter(sale__created_at__date__gte=start_date, sale__created_at__date__lte=end_date)
        .values("product_id", "product_name_uz", "product_name_ru")
        .annotate(qty_sold=Sum("quantity"), revenue=Sum("line_total"))
    )
    for row in pos_qs:
        key = row["product_id"] or row["product_name_uz"]
        entry = combined.setdefault(
            key,
            {
                "product_id": row["product_id"],
                "name_uz": row["product_name_uz"],
                "name_ru": row["product_name_ru"],
                "qty_sold": 0,
                "revenue": 0,
            },
        )
        entry["qty_sold"] += int(row["qty_sold"] or 0)
        entry["revenue"] += int(row["revenue"] or 0)

    ranked = sorted(combined.values(), key=lambda r: (r["qty_sold"], r["revenue"]), reverse=True)
    return ranked[:limit]


def get_dead_stock(days: int | None = None) -> list[dict]:
    window = int(days) if days is not None else int(getattr(settings, "DEAD_STOCK_DAYS", 14))
    window = max(1, window)
    cutoff_date = timezone.localdate() - timedelta(days=window - 1)

    sold_online_ids = set(
        OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
        .filter(order__created_at__date__gte=cutoff_date, product_id__isnull=False)
        .values_list("product_id", flat=True)
    )
    sold_pos_ids = set(
        PosSaleItem.objects.exclude(sale__status=PosSale.Status.REFUNDED)
        .filter(sale__created_at__date__gte=cutoff_date, product_id__isnull=False)
        .values_list("product_id", flat=True)
    )
    sold_ids = sold_online_ids | sold_pos_ids

    products = list(
        annotate_products_queryset(
            Product.objects.filter(is_active=True).exclude(id__in=sold_ids).select_related("category")
        )
    )
    dead = []
    for p in products:
        qty = p.available_stock
        if qty <= 0:
            continue
        unit_cost = int(p.cost_price or 0)
        if unit_cost == 0:
            latest_batch = p.batches.filter(cost_price__gt=0).order_by("-created_at", "-id").first()
            unit_cost = int(latest_batch.cost_price) if latest_batch else 0
        dead.append(
            {
                "product_id": p.id,
                "slug": p.slug,
                "barcode": p.barcode,
                "name_uz": p.name_uz,
                "name_ru": p.name_ru,
                "category_name_uz": p.category.name_uz,
                "unit": p.unit,
                "price": int(p.price),
                "cost_price": unit_cost,
                "available_stock": qty,
                "frozen_value": qty * unit_cost,
                "days_without_sale": window,
            }
        )
    dead.sort(key=lambda item: item["frozen_value"], reverse=True)
    return dead


def get_finance_pnl(range_key: str = "today", start_str: str | None = None, end_str: str | None = None) -> dict:
    start_date, end_date, resolved_key = _resolve_date_range(range_key, start_str, end_str)
    today = timezone.localdate()

    # Click & Collect orders
    orders_in_range = Order.objects.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)
    active_orders = orders_in_range.exclude(status=Order.Status.CANCELLED)
    cancelled_orders = orders_in_range.filter(status=Order.Status.CANCELLED)

    cc_revenue = int(active_orders.aggregate(t=Sum("total"))["t"] or 0)
    cc_orders_count = active_orders.count()
    cc_cancelled_count = cancelled_orders.count()
    cc_cancelled_total = int(cancelled_orders.aggregate(t=Sum("total"))["t"] or 0)

    # True COGS from exact FEFO allocated batches (non-cancelled Click & Collect)
    cc_cogs = int(
        OrderItemBatch.objects.filter(
            order_item__order__created_at__date__gte=start_date,
            order_item__order__created_at__date__lte=end_date,
            released=False,
        )
        .exclude(order_item__order__status=Order.Status.CANCELLED)
        .aggregate(c=Sum(F("qty_reserved") * F("batch__cost_price")))["c"]
        or 0
    )

    # POS sales
    pos_in_range = PosSale.objects.filter(created_at__date__gte=start_date, created_at__date__lte=end_date)
    active_pos = pos_in_range.filter(status=PosSale.Status.COMPLETED)
    refunded_pos = pos_in_range.filter(status=PosSale.Status.REFUNDED)

    pos_revenue = int(active_pos.aggregate(t=Sum("total"))["t"] or 0)
    pos_orders_count = active_pos.count()
    pos_refunded_count = refunded_pos.count()
    pos_refunded_total = int(refunded_pos.aggregate(t=Sum("total"))["t"] or 0)

    # True COGS from exact FEFO allocated batches (completed POS)
    pos_cogs = int(
        PosSaleBatch.objects.filter(
            sale_item__sale__created_at__date__gte=start_date,
            sale_item__sale__created_at__date__lte=end_date,
            released=False,
        )
        .exclude(sale_item__sale__status=PosSale.Status.REFUNDED)
        .aggregate(c=Sum(F("qty_deducted") * F("batch__cost_price")))["c"]
        or 0
    )

    total_revenue = cc_revenue + pos_revenue
    total_cogs = cc_cogs + pos_cogs
    gross_profit = total_revenue - total_cogs
    margin_percent = round((gross_profit / total_revenue) * 100, 1) if total_revenue > 0 else 0.0

    # Nasiya metrics
    nasiya_issued = int(
        CreditTransaction.objects.filter(
            tx_type=CreditTransaction.TxType.DEBT_ADD,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date,
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    nasiya_collected_raw = int(
        CreditTransaction.objects.filter(
            tx_type=CreditTransaction.TxType.REPAYMENT,
            created_at__date__gte=start_date,
            created_at__date__lte=end_date,
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    nasiya_collected = abs(nasiya_collected_raw)
    total_active_debt = int(
        CreditAccount.objects.filter(is_active=True, balance__gt=0).aggregate(s=Sum("balance"))["s"] or 0
    )
    overdue_debt = int(
        CreditAccount.objects.filter(
            is_active=True, balance__gt=0, next_due_date__lt=today
        ).aggregate(s=Sum("balance"))["s"]
        or 0
    )

    # Cash Shift discrepancies
    closed_shifts = CashShift.objects.filter(
        status=CashShift.Status.CLOSED,
        closed_at__date__gte=start_date,
        closed_at__date__lte=end_date,
    ).select_related("cashier")
    discrepancy_net = int(closed_shifts.aggregate(s=Sum("discrepancy"))["s"] or 0)
    discrepancy_shifts = [
        {
            "shift_id": s.id,
            "cashier_name": s.cashier.full_name or s.cashier.phone,
            "expected_cash": int(s.expected_cash),
            "actual_cash": int(s.actual_cash or 0),
            "discrepancy": int(s.discrepancy),
            "closed_at": s.closed_at.isoformat() if s.closed_at else None,
        }
        for s in closed_shifts
        if s.discrepancy != 0
    ]

    # Daily breakdown
    daily_map: dict[date, dict] = {}
    num_days = (end_date - start_date).days + 1
    for offset in range(num_days):
        day = start_date + timedelta(days=offset)
        daily_map[day] = {
            "date": day.isoformat(),
            "label": day.strftime("%d.%m"),
            "pos_revenue": 0,
            "online_revenue": 0,
            "revenue": 0,
            "cogs": 0,
            "gross_profit": 0,
            "orders_count": 0,
        }

    for o in active_orders.values("created_at", "total"):
        day = timezone.localtime(o["created_at"]).date() if timezone.is_aware(o["created_at"]) else o["created_at"].date()
        if day in daily_map:
            daily_map[day]["online_revenue"] += int(o["total"])
            daily_map[day]["revenue"] += int(o["total"])
            daily_map[day]["orders_count"] += 1

    for s in active_pos.values("created_at", "total"):
        day = timezone.localtime(s["created_at"]).date() if timezone.is_aware(s["created_at"]) else s["created_at"].date()
        if day in daily_map:
            daily_map[day]["pos_revenue"] += int(s["total"])
            daily_map[day]["revenue"] += int(s["total"])
            daily_map[day]["orders_count"] += 1

    # Allocate daily COGS
    cc_batch_rows = (
        OrderItemBatch.objects.filter(
            order_item__order__created_at__date__gte=start_date,
            order_item__order__created_at__date__lte=end_date,
            released=False,
        )
        .exclude(order_item__order__status=Order.Status.CANCELLED)
        .values("order_item__order__created_at", "qty_reserved", "batch__cost_price")
    )
    for row in cc_batch_rows:
        dt_val = row["order_item__order__created_at"]
        day = timezone.localtime(dt_val).date() if timezone.is_aware(dt_val) else dt_val.date()
        if day in daily_map:
            daily_map[day]["cogs"] += int(row["qty_reserved"]) * int(row["batch__cost_price"])

    pos_batch_rows = (
        PosSaleBatch.objects.filter(
            sale_item__sale__created_at__date__gte=start_date,
            sale_item__sale__created_at__date__lte=end_date,
            released=False,
        )
        .exclude(sale_item__sale__status=PosSale.Status.REFUNDED)
        .values("sale_item__sale__created_at", "qty_deducted", "batch__cost_price")
    )
    for row in pos_batch_rows:
        dt_val = row["sale_item__sale__created_at"]
        day = timezone.localtime(dt_val).date() if timezone.is_aware(dt_val) else dt_val.date()
        if day in daily_map:
            daily_map[day]["cogs"] += int(row["qty_deducted"]) * int(row["batch__cost_price"])

    daily_series = []
    for day in sorted(daily_map.keys()):
        item = daily_map[day]
        item["gross_profit"] = item["revenue"] - item["cogs"]
        daily_series.append(item)

    dead_stock = get_dead_stock()
    return {
        "range": resolved_key,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "summary": {
            "total_revenue": total_revenue,
            "pos_revenue": pos_revenue,
            "click_collect_revenue": cc_revenue,
            "pos_orders_count": pos_orders_count,
            "click_collect_orders_count": cc_orders_count,
            "cogs": total_cogs,
            "gross_profit": gross_profit,
            "margin_percent": margin_percent,
            "refunds_count": cc_cancelled_count + pos_refunded_count,
            "refunds_total": cc_cancelled_total + pos_refunded_total,
            "nasiya_issued": nasiya_issued,
            "nasiya_collected": nasiya_collected,
            "total_active_debt": total_active_debt,
            "overdue_debt": overdue_debt,
            "shift_discrepancy_net": discrepancy_net,
            "shift_discrepancy_count": len(discrepancy_shifts),
            "dead_stock_count": len(dead_stock),
            "dead_stock_frozen_value": sum(d["frozen_value"] for d in dead_stock),
        },
        "daily": daily_series,
        "top_products": get_top_products(limit=10, start_date=start_date, end_date=end_date),
        "dead_stock": dead_stock,
        "discrepancy_shifts": discrepancy_shifts,
    }


def _safe_spreadsheet_cell(value):
    """Neutralize CSV/Excel formula injection (OWASP CWE-1236)."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _safe_row(values):
    return [_safe_spreadsheet_cell(v) for v in values]


def export_finance_pnl_csv(pnl: dict) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_safe_row(["Yelkadosh Market — P&L Report", f"{pnl['start_date']} .. {pnl['end_date']}"]))
    writer.writerow([])
    writer.writerow(["Ko'rsatkich", "Qiymat"])
    for k, v in pnl["summary"].items():
        writer.writerow(_safe_row([k, v]))
    writer.writerow([])
    writer.writerow(["Sana", "POS Tushum", "Click&Collect Tushum", "Jami Tushum", "COGS", "Yalpi Foyda", "Buyurtmalar"])
    for d in pnl["daily"]:
        writer.writerow(_safe_row([d["date"], d["pos_revenue"], d["online_revenue"], d["revenue"], d["cogs"], d["gross_profit"], d["orders_count"]]))
    writer.writerow([])
    writer.writerow(["O'lik zaxira (Dead Stock)"])
    writer.writerow(["Mahsulot", "Shtrix-kod", "Qoldiq", "Tannarx", "Muzlatilgan kapital"])
    for item in pnl["dead_stock"]:
        writer.writerow(_safe_row([item["name_uz"], item["barcode"] or "", item["available_stock"], item["cost_price"], item["frozen_value"]]))
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_finance_pnl_xlsx(pnl: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "P&L Summary"
    ws.append(_safe_row(["Yelkadosh Market — P&L Report", f"{pnl['start_date']} .. {pnl['end_date']}"]))
    ws.append([])
    ws.append(["Metric", "Value"])
    for k, v in pnl["summary"].items():
        ws.append(_safe_row([k, v]))

    ws_daily = wb.create_sheet("Daily")
    ws_daily.append(["Date", "POS Revenue", "Click&Collect Revenue", "Total Revenue", "COGS", "Gross Profit", "Orders"])
    for d in pnl["daily"]:
        ws_daily.append(_safe_row([d["date"], d["pos_revenue"], d["online_revenue"], d["revenue"], d["cogs"], d["gross_profit"], d["orders_count"]]))

    ws_top = wb.create_sheet("Top Products")
    ws_top.append(["Product (UZ)", "Product (RU)", "Qty Sold", "Revenue"])
    for p in pnl["top_products"]:
        ws_top.append(_safe_row([p["name_uz"], p["name_ru"], p["qty_sold"], p["revenue"]]))

    ws_dead = wb.create_sheet("Dead Stock")
    ws_dead.append(["Product", "Barcode", "Stock", "Cost Price", "Frozen Value"])
    for item in pnl["dead_stock"]:
        ws_dead.append(_safe_row([item["name_uz"], item["barcode"] or "", item["available_stock"], item["cost_price"], item["frozen_value"]]))

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def get_owner_today_summary() -> dict:
    today = timezone.localdate()
    today_orders = Order.objects.filter(created_at__date=today)
    orders_count = today_orders.count()
    completed_count = today_orders.filter(status=Order.Status.COMPLETED).count()
    cancelled_count = today_orders.filter(status=Order.Status.CANCELLED).count()
    reserved_count = Order.objects.filter(
        status__in=[Order.Status.RECEIVED, Order.Status.PREPARING, Order.Status.READY]
    ).count()
    cashback_issued = int(
        CashbackTransaction.objects.filter(
            tx_type=CashbackTransaction.TxType.EARN,
            created_at__date=today,
        ).aggregate(total=Sum("amount"))["total"]
        or 0
    )
    alerts = get_alerts_data()
    pnl = get_finance_pnl("today")
    s = pnl["summary"]

    return {
        "date": today.isoformat(),
        "revenue": s["total_revenue"],
        "click_collect_revenue": s["click_collect_revenue"],
        "pos_revenue": s["pos_revenue"],
        "pos_orders_count": s["pos_orders_count"],
        "cogs": s["cogs"],
        "gross_profit": s["gross_profit"],
        "margin_percent": s["margin_percent"],
        "nasiya_issued_today": s["nasiya_issued"],
        "nasiya_collected_today": s["nasiya_collected"],
        "shift_discrepancy_net": s["shift_discrepancy_net"],
        "shift_discrepancy_count": s["shift_discrepancy_count"],
        "refunds_count": s["refunds_count"],
        "refunds_total": s["refunds_total"],
        "orders_count": orders_count,
        "completed_count": completed_count,
        "cancelled_count": cancelled_count,
        "reserved_count": reserved_count,
        "cashback_issued": cashback_issued,
        "low_stock_count": len(alerts["low_stock"]),
        "expiring_soon_count": len(alerts["expiring_soon"]),
        "top_products": get_top_products(limit=5, days=1),
    }


def get_dashboard_data() -> dict:
    today = timezone.localdate()
    summary = get_owner_today_summary()

    sales_7d = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        day_qs = Order.objects.filter(created_at__date=day).exclude(status=Order.Status.CANCELLED)
        pos_qs = PosSale.objects.filter(created_at__date=day, status=PosSale.Status.COMPLETED)
        day_revenue = int(day_qs.aggregate(total=Sum("total"))["total"] or 0) + int(
            pos_qs.aggregate(total=Sum("total"))["total"] or 0
        )
        sales_7d.append(
            {
                "date": day.isoformat(),
                "label": day.strftime("%d.%m"),
                "revenue": day_revenue,
                "orders_count": day_qs.count() + pos_qs.count(),
            }
        )

    return {
        "kpis": {
            "today_revenue": summary["revenue"],
            "reserved_orders": summary["reserved_count"],
            "low_stock_count": summary["low_stock_count"],
            "expiring_soon_count": summary["expiring_soon_count"],
            "today_orders_count": summary["orders_count"],
            "cancelled_today_count": summary["cancelled_count"],
            "cashback_issued_today": summary["cashback_issued"],
        },
        "sales_7d": sales_7d,
        "top_products": get_top_products(limit=5, days=7),
    }
