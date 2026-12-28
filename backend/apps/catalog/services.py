from django.core.cache import cache
from django.db.models import IntegerField, Min, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime

BANNERS_CACHE_KEY = "catalog:active_banners:v1"
BANNERS_CACHE_TTL = 120
BUNDLES_CACHE_KEY = "catalog:active_bundles:v1"
BUNDLES_CACHE_TTL = 120


def invalidate_banners_cache() -> None:
    cache.delete(BANNERS_CACHE_KEY)


def invalidate_bundles_cache() -> None:
    cache.delete(BUNDLES_CACHE_KEY)


def _get_bundles_structure() -> list[dict]:
    """Cached static bundle structure (titles, bundle price, component ids/quantities)."""
    from .models import Bundle

    cached = cache.get(BUNDLES_CACHE_KEY)
    if cached is None:
        qs = (
            Bundle.objects.filter(is_active=True)
            .prefetch_related("items")
            .order_by("sort_order", "id")
        )
        cached = [
            {
                "id": bundle.id,
                "title_uz": bundle.title_uz,
                "title_ru": bundle.title_ru,
                "desc_uz": bundle.desc_uz,
                "desc_ru": bundle.desc_ru,
                "image": bundle.image,
                "bundle_price": bundle.bundle_price,
                "sort_order": bundle.sort_order,
                "items": [
                    {"product_id": item.product_id, "quantity": item.quantity}
                    for item in bundle.items.all()
                ],
            }
            for bundle in qs
        ]
        cache.set(BUNDLES_CACHE_KEY, cached, timeout=BUNDLES_CACHE_TTL)
    return cached


def get_active_bundles_serialized() -> list[dict]:
    """Active bundles with live FEFO stock, original totals and savings computed per request.

    The bundle structure is cached for 120s (invalidated on save/delete), but stock
    availability and prices are always read live so `is_available` never goes stale.
    """
    from .models import Product

    structure = _get_bundles_structure()
    product_ids = {item["product_id"] for bundle in structure for item in bundle["items"]}
    products = {
        p.id: p
        for p in annotate_products_queryset(
            Product.objects.filter(id__in=product_ids, is_active=True)
        )
    }

    result: list[dict] = []
    for bundle in structure:
        items: list[dict] = []
        original_total = 0
        available = True
        for entry in bundle["items"]:
            product = products.get(entry["product_id"])
            if product is None:
                available = False
                continue
            stock = product.available_stock
            line_total = product.price * entry["quantity"]
            original_total += line_total
            if stock < entry["quantity"]:
                available = False
            items.append(
                {
                    "product_id": product.id,
                    "slug": product.slug,
                    "name_uz": product.name_uz,
                    "name_ru": product.name_ru,
                    "unit": product.unit,
                    "price": product.price,
                    "image": product.image_url or None,
                    "quantity": entry["quantity"],
                    "available_stock": stock,
                    "line_total": line_total,
                }
            )
        if len(items) != len(bundle["items"]) or not items:
            available = False
        result.append(
            {
                "id": bundle["id"],
                "title_uz": bundle["title_uz"],
                "title_ru": bundle["title_ru"],
                "desc_uz": bundle["desc_uz"],
                "desc_ru": bundle["desc_ru"],
                "image": bundle["image"] or None,
                "bundle_price": bundle["bundle_price"],
                "sort_order": bundle["sort_order"],
                "is_active": True,
                "items": items,
                "original_total": original_total,
                "savings_amount": max(0, original_total - bundle["bundle_price"]),
                "is_available": available,
            }
        )
    return result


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
