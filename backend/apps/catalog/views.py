from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.services import log_audit
from apps.core.exceptions import LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsOwner, IsStaffOrOwner

from .media_utils import (
    BANNER_DESKTOP_MAX_WIDTH,
    BANNER_MOBILE_MAX_WIDTH,
    PRODUCT_MAX_WIDTH,
    WEBP_QUALITY,
    save_optimized_webp,
)
from .models import Banner, Bundle, Category, Favorite, Product, ProductRequest, StockBatch
from .serializers import (
    AdminProductUpdateSerializer,
    AdminStockBatchCreateSerializer,
    BannerReorderSerializer,
    BannerSerializer,
    BannerWriteSerializer,
    BundleAdminSerializer,
    BundleWriteSerializer,
    CategorySerializer,
    ProductImageUploadSerializer,
    ProductRequestAdminSerializer,
    ProductRequestCreateSerializer,
    ProductRequestStatusSerializer,
    ProductSerializer,
    QuickDiscountSerializer,
    StockBatchSerializer,
)
from .services import (
    annotate_products_queryset,
    apply_product_filters,
    get_active_banners_serialized,
    get_active_bundles_serialized,
    invalidate_banners_cache,
)


class CategoryListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        categories = (
            Category.objects.filter(is_active=True)
            .annotate(product_count=Count("products", filter=Q(products__is_active=True)))
            .order_by("sort_order", "id")
        )
        return Response(CategorySerializer(categories, many=True).data)


class ProductListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = annotate_products_queryset(
            Product.objects.filter(is_active=True).select_related("category")
        )
        filtered = apply_product_filters(qs, request.query_params)
        items = list(filtered)
        fav_ids = set()
        if request.user and request.user.is_authenticated:
            fav_ids = set(
                Favorite.objects.filter(user=request.user).values_list("product_id", flat=True)
            )
        serializer = ProductSerializer(items, many=True, context={"request": request, "fav_ids": fav_ids})
        return Response({"count": len(items), "results": serializer.data})


class ProductDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug: str):
        product = annotate_products_queryset(
            Product.objects.filter(slug=slug, is_active=True).select_related("category")
        ).first()
        if not product:
            raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))
        return Response(ProductSerializer(product, context={"request": request}).data)


class ProductBarcodeLookupView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, barcode: str):
        clean = (barcode or "").strip()
        if not clean:
            raise LocalizedBadRequest(tr("Shtrix-kod kiritilmagan.", "Штрих-код не указан."))
        product = annotate_products_queryset(
            Product.objects.filter(barcode__iexact=clean, is_active=True).select_related("category")
        ).first()
        if not product:
            product = annotate_products_queryset(
                Product.objects.filter(sku__iexact=clean, is_active=True).select_related("category")
            ).first()
        if not product:
            raise LocalizedNotFound(
                tr("Bu shtrix-kod bo'yicha mahsulot topilmadi.", "Товар с таким штрих-кодом не найден.")
            )
        return Response(ProductSerializer(product, context={"request": request}).data)


class AdminProductQuickDiscountView(APIView):
    permission_classes = [IsOwner]

    def post(self, request, pk: int):
        serializer = QuickDiscountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        discount_percent = serializer.validated_data["discount_percent"]
        reason = serializer.validated_data["reason"]

        with transaction.atomic():
            product = Product.objects.select_for_update().select_related("category").filter(pk=pk).first()
            if not product:
                raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))

            base_price = product.old_price if (product.old_price and product.old_price > product.price) else product.price
            new_price = max(100, int(round(base_price * (100 - discount_percent) / 100)))
            old_snapshot = {
                "price": product.price,
                "old_price": product.old_price,
                "is_flash_sale": product.is_flash_sale,
            }
            product.old_price = base_price
            product.price = new_price
            product.is_flash_sale = True
            product.save(update_fields=["price", "old_price", "is_flash_sale", "updated_at"])

            log_audit(
                actor=request.user,
                action="product_quick_discount",
                entity_type="product",
                entity_id=product.id,
                old_value=old_snapshot,
                new_value={
                    "price": product.price,
                    "old_price": product.old_price,
                    "is_flash_sale": product.is_flash_sale,
                    "discount_percent": discount_percent,
                },
                reason=reason,
            )

        annotated = annotate_products_queryset(
            Product.objects.filter(pk=pk).select_related("category")
        ).first()
        return Response(ProductSerializer(annotated, context={"request": request}).data)


class AdminProductUpdateView(APIView):
    permission_classes = [IsOwner]

    def patch(self, request, pk: int):
        serializer = AdminProductUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reason = (data.get("reason") or "").strip()

        with transaction.atomic():
            product = Product.objects.select_for_update().select_related("category").filter(pk=pk).first()
            if not product:
                raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))

            old_snapshot = {
                "price": product.price,
                "old_price": product.old_price,
                "is_flash_sale": product.is_flash_sale,
                "is_active": product.is_active,
            }

            price_changed = (
                ("price" in data and data["price"] != product.price)
                or ("old_price" in data and data["old_price"] != product.old_price)
            )
            if price_changed and not reason:
                raise LocalizedBadRequest(
                    tr("Narx o'zgarishi uchun sabab (reason) kiritish shart.", "Для изменения цены необходимо указать причину (reason).")
                )

            update_fields = ["updated_at"]
            for field in ("price", "old_price", "cost_price", "barcode", "sku", "is_flash_sale", "is_active"):
                if field in data:
                    setattr(product, field, data[field])
                    update_fields.append(field)
            product.save(update_fields=update_fields)

            new_snapshot = {
                "price": product.price,
                "old_price": product.old_price,
                "is_flash_sale": product.is_flash_sale,
                "is_active": product.is_active,
            }
            if reason or price_changed or old_snapshot != new_snapshot:
                log_audit(
                    actor=request.user,
                    action="product_update",
                    entity_type="product",
                    entity_id=product.id,
                    old_value=old_snapshot,
                    new_value=new_snapshot,
                    reason=reason or "Mahsulot holati yangilandi",
                )

        annotated = annotate_products_queryset(
            Product.objects.filter(pk=pk).select_related("category")
        ).first()
        return Response(ProductSerializer(annotated, context={"request": request}).data)


class AdminStockBatchCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request):
        serializer = AdminStockBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            product = Product.objects.select_for_update().filter(pk=data["product_id"]).first()
            if not product:
                raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))

            batch = StockBatch.objects.create(
                product=product,
                quantity=data["quantity"],
                expiry_date=data["expiry_date"],
                cost_price=data["cost_price"],
                batch_code=data.get("batch_code", ""),
            )
            log_audit(
                actor=request.user,
                action="stock_batch_added",
                entity_type="stock_batch",
                entity_id=batch.id,
                old_value=None,
                new_value={
                    "product_id": product.id,
                    "product_slug": product.slug,
                    "quantity": batch.quantity,
                    "expiry_date": batch.expiry_date.isoformat(),
                    "cost_price": batch.cost_price,
                },
                reason=data["reason"],
            )

        return Response(StockBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


def _banner_snapshot(banner: Banner) -> dict:
    return {
        "id": banner.id,
        "title_uz": banner.title_uz,
        "title_ru": banner.title_ru,
        "cta_url": banner.cta_url,
        "bg_color": banner.bg_color,
        "sort_order": banner.sort_order,
        "is_active": banner.is_active,
        "starts_at": banner.starts_at.isoformat() if banner.starts_at else None,
        "ends_at": banner.ends_at.isoformat() if banner.ends_at else None,
        "desktop_image": banner.desktop_image,
        "mobile_image": banner.mobile_image,
    }


class BannerListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(get_active_banners_serialized())


class AdminBannerListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        banners = Banner.objects.all().order_by("sort_order", "id")
        return Response(BannerSerializer(banners, many=True).data)

    def post(self, request):
        serializer = BannerWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        desktop_file = data.pop("desktop_image_file", None)
        mobile_file = data.pop("mobile_image_file", None)
        reason = (data.pop("reason", "") or "").strip()

        if desktop_file is not None:
            data["desktop_image"] = save_optimized_webp(
                desktop_file,
                subdir="banners",
                max_width=BANNER_DESKTOP_MAX_WIDTH,
                quality=WEBP_QUALITY,
            )
        if mobile_file is not None:
            data["mobile_image"] = save_optimized_webp(
                mobile_file,
                subdir="banners",
                max_width=BANNER_MOBILE_MAX_WIDTH,
                quality=WEBP_QUALITY,
            )

        with transaction.atomic():
            banner = Banner.objects.create(**data)
            log_audit(
                actor=request.user,
                action="banner_created",
                entity_type="banner",
                entity_id=banner.id,
                old_value=None,
                new_value=_banner_snapshot(banner),
                reason=reason or f"Yangi banner qo'shildi: {banner.title_uz}",
            )
        return Response(BannerSerializer(banner).data, status=status.HTTP_201_CREATED)


class AdminBannerDetailView(APIView):
    permission_classes = [IsStaffOrOwner]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, pk: int):
        banner = Banner.objects.filter(pk=pk).first()
        if not banner:
            raise LocalizedNotFound(tr("Banner topilmadi.", "Баннер не найден."))
        return Response(BannerSerializer(banner).data)

    def patch(self, request, pk: int):
        banner = Banner.objects.filter(pk=pk).first()
        if not banner:
            raise LocalizedNotFound(tr("Banner topilmadi.", "Баннер не найден."))
        serializer = BannerWriteSerializer(banner, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        desktop_file = data.pop("desktop_image_file", None)
        mobile_file = data.pop("mobile_image_file", None)
        reason = (data.pop("reason", "") or "").strip()

        if desktop_file is not None:
            data["desktop_image"] = save_optimized_webp(
                desktop_file,
                subdir="banners",
                max_width=BANNER_DESKTOP_MAX_WIDTH,
                quality=WEBP_QUALITY,
            )
        if mobile_file is not None:
            data["mobile_image"] = save_optimized_webp(
                mobile_file,
                subdir="banners",
                max_width=BANNER_MOBILE_MAX_WIDTH,
                quality=WEBP_QUALITY,
            )

        with transaction.atomic():
            banner = Banner.objects.select_for_update().filter(pk=pk).first()
            if not banner:
                raise LocalizedNotFound(tr("Banner topilmadi.", "Баннер не найден."))
            old_snapshot = _banner_snapshot(banner)
            for field, val in data.items():
                setattr(banner, field, val)
            banner.save()
            log_audit(
                actor=request.user,
                action="banner_updated",
                entity_type="banner",
                entity_id=banner.id,
                old_value=old_snapshot,
                new_value=_banner_snapshot(banner),
                reason=reason or f"Banner yangilandi: {banner.title_uz}",
            )
        return Response(BannerSerializer(banner).data)

    def delete(self, request, pk: int):
        with transaction.atomic():
            banner = Banner.objects.select_for_update().filter(pk=pk).first()
            if not banner:
                raise LocalizedNotFound(tr("Banner topilmadi.", "Баннер не найден."))
            old_snapshot = _banner_snapshot(banner)
            banner_id = banner.id
            banner_title = banner.title_uz
            banner.delete()
            log_audit(
                actor=request.user,
                action="banner_deleted",
                entity_type="banner",
                entity_id=banner_id,
                old_value=old_snapshot,
                new_value=None,
                reason=f"Banner o'chirildi: {banner_title}",
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminBannerReorderView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request):
        serializer = BannerReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ordered_ids = serializer.validated_data["ordered_ids"]
        reason = (serializer.validated_data.get("reason") or "").strip()

        with transaction.atomic():
            existing = {b.id: b for b in Banner.objects.select_for_update().filter(id__in=ordered_ids)}
            if len(existing) != len(set(ordered_ids)):
                raise LocalizedBadRequest(
                    tr("Ba'zi bannerlar topilmadi.", "Некоторые баннеры не найдены.")
                )
            old_order = list(
                Banner.objects.order_by("sort_order", "id").values_list("id", flat=True)
            )
            seen = set()
            sort_idx = 1
            for bid in ordered_ids:
                if bid in seen:
                    continue
                seen.add(bid)
                b = existing[bid]
                b.sort_order = sort_idx
                b.save(update_fields=["sort_order", "updated_at"])
                sort_idx += 1
            invalidate_banners_cache()
            log_audit(
                actor=request.user,
                action="banner_reordered",
                entity_type="banner",
                entity_id="order",
                old_value={"ordered_ids": old_order},
                new_value={"ordered_ids": ordered_ids},
                reason=reason or "Bannerlar tartibi yangilandi",
            )
        banners = Banner.objects.all().order_by("sort_order", "id")
        return Response(BannerSerializer(banners, many=True).data)


class AdminProductImageUploadView(APIView):
    permission_classes = [IsStaffOrOwner]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk: int):
        serializer = ProductImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uploaded = serializer.validated_data["image"]
        reason = (serializer.validated_data.get("reason") or "").strip()

        product = Product.objects.filter(pk=pk).first()
        if not product:
            raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))

        webp_url = save_optimized_webp(
            uploaded,
            subdir="products",
            max_width=PRODUCT_MAX_WIDTH,
            quality=WEBP_QUALITY,
        )

        with transaction.atomic():
            product = Product.objects.select_for_update().select_related("category").filter(pk=pk).first()
            if not product:
                raise LocalizedNotFound(tr("Mahsulot topilmadi.", "Товар не найден."))
            old_url = product.image_url
            product.image_url = webp_url
            gallery = [u for u in (product.gallery_urls or []) if u and u != webp_url]
            product.gallery_urls = [webp_url] + gallery[:4]
            product.save(update_fields=["image_url", "gallery_urls", "updated_at"])
            log_audit(
                actor=request.user,
                action="product_image_uploaded",
                entity_type="product",
                entity_id=product.id,
                old_value={"image_url": old_url},
                new_value={"image_url": webp_url},
                reason=reason or f"Mahsulot rasmi WebP formatida yuklandi: {product.name_uz}",
            )

        annotated = annotate_products_queryset(
            Product.objects.filter(pk=pk).select_related("category")
        ).first()
        return Response(ProductSerializer(annotated, context={"request": request}).data)


def _bundle_snapshot(bundle: Bundle) -> dict:
    return {
        "title_uz": bundle.title_uz,
        "bundle_price": bundle.bundle_price,
        "is_active": bundle.is_active,
        "sort_order": bundle.sort_order,
        "items": [
            {"product_id": item.product_id, "quantity": item.quantity}
            for item in bundle.items.all()
        ],
    }


class BundleListView(APIView):
    """Public ready-made combos with live stock availability (structure cached 120s)."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(get_active_bundles_serialized())


class AdminBundleListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = Bundle.objects.prefetch_related("items__product").order_by("sort_order", "id")
        return Response(BundleAdminSerializer(qs, many=True).data)

    def post(self, request):
        serializer = BundleWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = (serializer.validated_data.get("reason") or "").strip()
        bundle = serializer.save()
        log_audit(
            actor=request.user,
            action="bundle_created",
            entity_type="bundle",
            entity_id=bundle.id,
            old_value=None,
            new_value=_bundle_snapshot(bundle),
            reason=reason or f"Yangi tayyor to'plam qo'shildi: {bundle.title_uz}",
        )
        return Response(BundleAdminSerializer(bundle).data, status=status.HTTP_201_CREATED)


class AdminBundleDetailView(APIView):
    permission_classes = [IsStaffOrOwner]

    def patch(self, request, pk: int):
        serializer = BundleWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        reason = (serializer.validated_data.get("reason") or "").strip()

        with transaction.atomic():
            bundle = Bundle.objects.select_for_update().prefetch_related("items").filter(pk=pk).first()
            if not bundle:
                raise LocalizedNotFound(tr("To'plam topilmadi.", "Набор не найден."))
            old_snapshot = _bundle_snapshot(bundle)
            bundle = serializer.update(bundle, serializer.validated_data)
            log_audit(
                actor=request.user,
                action="bundle_updated",
                entity_type="bundle",
                entity_id=bundle.id,
                old_value=old_snapshot,
                new_value=_bundle_snapshot(bundle),
                reason=reason or f"To'plam yangilandi: {bundle.title_uz}",
            )
        return Response(BundleAdminSerializer(bundle).data)

    def delete(self, request, pk: int):
        with transaction.atomic():
            bundle = Bundle.objects.select_for_update().prefetch_related("items").filter(pk=pk).first()
            if not bundle:
                raise LocalizedNotFound(tr("To'plam topilmadi.", "Набор не найден."))
            old_snapshot = _bundle_snapshot(bundle)
            bundle_id = bundle.id
            bundle_title = bundle.title_uz
            bundle.delete()
            log_audit(
                actor=request.user,
                action="bundle_deleted",
                entity_type="bundle",
                entity_id=bundle_id,
                old_value=old_snapshot,
                new_value=None,
                reason=f"To'plam o'chirildi: {bundle_title}",
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductRequestCreateView(APIView):
    """Public throttled endpoint to capture demand for products not in the catalog."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "product_request"

    def post(self, request):
        serializer = ProductRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        query_text = data["query_text"]
        normalized = query_text.lower()

        with transaction.atomic():
            existing = (
                ProductRequest.objects.select_for_update()
                .filter(query_normalized=normalized)
                .exclude(status=ProductRequest.Status.STOCKED)
                .order_by("-created_at")
                .first()
            )
            if existing:
                existing.count += 1
                if data.get("customer_phone"):
                    existing.customer_phone = data["customer_phone"]
                if data.get("customer_name"):
                    existing.customer_name = data["customer_name"]
                existing.save(update_fields=["count", "customer_phone", "customer_name", "updated_at"])
                product_request = existing
                created = False
            else:
                product_request = ProductRequest.objects.create(
                    query_text=query_text,
                    query_normalized=normalized,
                    customer_phone=data.get("customer_phone", ""),
                    customer_name=data.get("customer_name", ""),
                )
                created = True

        # Concise Telegram alert to the owner (no-op when BOT_NOTIFY_URL is unset).
        from apps.notifications.dispatcher import dispatch_notification

        dispatch_notification(
            "product_request",
            {
                "query_text": product_request.query_text,
                "customer_name": product_request.customer_name,
                "customer_phone": product_request.customer_phone,
                "count": product_request.count,
                "lang": getattr(request, "lang", "uz"),
            },
        )

        return Response(
            {
                "id": product_request.id,
                "query_text": product_request.query_text,
                "count": product_request.count,
                "status": product_request.status,
                "created": created,
                "detail": tr(
                    "Rahmat! So'rovingiz qabul qilindi — bu mahsulotni olib kelishga harakat qilamiz.",
                    "Спасибо! Ваш запрос принят — мы постараемся привезти этот товар.",
                ),
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class AdminProductRequestListView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = ProductRequest.objects.all()
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter in ProductRequest.Status.values:
            qs = qs.filter(status=status_filter)
        return Response(ProductRequestAdminSerializer(qs[:200], many=True).data)


class AdminProductRequestDetailView(APIView):
    permission_classes = [IsStaffOrOwner]

    def patch(self, request, pk: int):
        serializer = ProductRequestStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = (serializer.validated_data.get("reason") or "").strip()

        with transaction.atomic():
            product_request = ProductRequest.objects.select_for_update().filter(pk=pk).first()
            if not product_request:
                raise LocalizedNotFound(tr("So'rov topilmadi.", "Запрос не найден."))
            old_status = product_request.status
            product_request.status = serializer.validated_data["status"]
            product_request.save(update_fields=["status", "updated_at"])
            log_audit(
                actor=request.user,
                action="product_request_status_updated",
                entity_type="product_request",
                entity_id=product_request.id,
                old_value={"status": old_status},
                new_value={"status": product_request.status},
                reason=reason or f"So'rov holati yangilandi: {product_request.query_text}",
            )
        return Response(ProductRequestAdminSerializer(product_request).data)
