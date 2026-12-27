from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_audit
from apps.core.exceptions import LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsOwner, IsStaffOrOwner

from .models import Category, Favorite, Product, StockBatch
from .serializers import (
    AdminProductUpdateSerializer,
    AdminStockBatchCreateSerializer,
    CategorySerializer,
    ProductSerializer,
    QuickDiscountSerializer,
    StockBatchSerializer,
)
from .services import annotate_products_queryset, apply_product_filters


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
