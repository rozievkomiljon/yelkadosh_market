from datetime import timedelta

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from apps.catalog.models import Product, StockBatch
from apps.catalog.services import annotate_products_queryset
from apps.loyalty.models import CashbackTransaction
from apps.orders.models import Order, OrderItem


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


def get_top_products(limit: int = 5, days: int | None = None) -> list[dict]:
    qs = OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
    if days is not None:
        start_date = timezone.localdate() - timedelta(days=days - 1)
        qs = qs.filter(order__created_at__date__gte=start_date)
    rows = (
        qs.values("product_id", "product_name_uz", "product_name_ru")
        .annotate(qty_sold=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-qty_sold", "-revenue")[:limit]
    )
    return [
        {
            "product_id": row["product_id"],
            "name_uz": row["product_name_uz"],
            "name_ru": row["product_name_ru"],
            "qty_sold": int(row["qty_sold"] or 0),
            "revenue": int(row["revenue"] or 0),
        }
        for row in rows
    ]


def get_owner_today_summary() -> dict:
    today = timezone.localdate()
    today_orders = Order.objects.filter(created_at__date=today)
    active_orders = today_orders.exclude(status=Order.Status.CANCELLED)
    revenue = int(active_orders.aggregate(total=Sum("total"))["total"] or 0)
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
    return {
        "date": today.isoformat(),
        "revenue": revenue,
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
        day_revenue = int(day_qs.aggregate(total=Sum("total"))["total"] or 0)
        sales_7d.append(
            {
                "date": day.isoformat(),
                "label": day.strftime("%d.%m"),
                "revenue": day_revenue,
                "orders_count": day_qs.count(),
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
