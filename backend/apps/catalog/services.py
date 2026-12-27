from django.core.cache import cache
from django.db.models import IntegerField, Min, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime

BANNERS_CACHE_KEY = "catalog:active_banners:v1"
BANNERS_CACHE_TTL = 120


def invalidate_banners_cache() -> None:
    cache.delete(BANNERS_CACHE_KEY)


def get_active_banners_serialized() -> list[dict]:
    """Return currently active banners, cached for 120s with exact date-window filtering."""
    from .models import Banner
    from .serializers import BannerSerializer

    cached = cache.get(BANNERS_CACHE_KEY)
    if cached is None:
        qs = Banner.objects.filter(is_active=True).order_by("sort_order", "id")
        cached = BannerSerializer(qs, many=True).data
        cache.set(BANNERS_CACHE_KEY, list(cached), timeout=BANNERS_CACHE_TTL)

    now = timezone.now()
    visible: list[dict] = []
    for item in cached:
        starts_raw = item.get("starts_at")
        ends_raw = item.get("ends_at")
        if starts_raw:
            starts_dt = parse_datetime(starts_raw) if isinstance(starts_raw, str) else starts_raw
            if starts_dt is not None:
                if timezone.is_naive(starts_dt):
                    starts_dt = timezone.make_aware(starts_dt)
                if starts_dt > now:
                    continue
        if ends_raw:
            ends_dt = parse_datetime(ends_raw) if isinstance(ends_raw, str) else ends_raw
            if ends_dt is not None:
                if timezone.is_naive(ends_dt):
                    ends_dt = timezone.make_aware(ends_dt)
                if ends_dt < now:
                    continue
        visible.append(item)
    return visible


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
    elif sort == "newest":
        qs = qs.order_by("-created_at", "-id")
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
