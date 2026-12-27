from django.db.models import IntegerField, Min, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone


def annotate_products_queryset(qs):
    today = timezone.localdate()
    valid_batch_filter = Q(batches__expiry_date__gte=today, batches__quantity__gt=0)
    return qs.annotate(
        _available_stock=Coalesce(
            Sum("batches__quantity", filter=valid_batch_filter),
            Value(0),
            output_field=IntegerField(),
        ),
        _nearest_expiry_date=Min("batches__expiry_date", filter=valid_batch_filter),
    )


def apply_product_filters(qs, params):
    search = (params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(name_uz__icontains=search)
            | Q(name_ru__icontains=search)
            | Q(desc_uz__icontains=search)
            | Q(desc_ru__icontains=search)
            | Q(slug__icontains=search)
            | Q(barcode__icontains=search)
            | Q(sku__icontains=search)
        )

    category = (params.get("category") or "").strip()
    if category:
        if category.isdigit():
            qs = qs.filter(category_id=int(category))
        else:
            qs = qs.filter(category__slug=category)

    in_stock = (params.get("in_stock") or "").strip().lower()
    if in_stock in ("1", "true", "yes"):
        qs = qs.filter(_available_stock__gt=0)

    on_sale = (params.get("on_sale") or "").strip().lower()
    if on_sale in ("1", "true", "yes"):
        qs = qs.filter(old_price__isnull=False)

    is_flash_sale = (params.get("is_flash_sale") or "").strip().lower()
    if is_flash_sale in ("1", "true", "yes"):
        qs = qs.filter(is_flash_sale=True)

    sort = (params.get("sort") or "popular").strip().lower()
    if sort == "price_asc":
        qs = qs.order_by("price", "id")
    elif sort == "price_desc":
        qs = qs.order_by("-price", "id")
    elif sort == "discount":
        # Sort in Python when exact discount percentage ordering is requested, keeping stable base order.
        return sorted(
            qs,
            key=lambda p: (p.discount_percent, 1 if p.is_flash_sale else 0, p.available_stock),
            reverse=True,
        )
    else:
        qs = qs.order_by("-is_popular", "-is_flash_sale", "id")

    if on_sale in ("1", "true", "yes"):
        return [p for p in qs if p.old_price and p.old_price > p.price]

    return qs
