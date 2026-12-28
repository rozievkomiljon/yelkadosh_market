import re

from django.db import transaction
from rest_framework import serializers

from apps.core.i18n import tr

from .models import Banner, Bundle, BundleItem, Category, Product, ProductRequest, StockBatch

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def validate_safe_cta_url(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        return "/catalog"
    lower = clean.lower()
    if lower.startswith("/") and not lower.startswith("//"):
        return clean
    if lower.startswith("https://") or lower.startswith("http://"):
        return clean
    raise serializers.ValidationError(
        tr(
            "Havola '/' yoki 'https://' bilan boshlanishi kerak.",
            "Ссылка должна начинаться с '/' или 'https://'.",
        )
    )


def validate_hex_color(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        return "#ECFDF5"
    if not HEX_COLOR_RE.match(clean):
        raise serializers.ValidationError(
            tr(
                "Rang HEX formatida bo'lishi kerak (masalan: #ECFDF5).",
                "Цвет должен быть в формате HEX (например: #ECFDF5).",
            )
        )
    return clean.upper()


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ("id", "slug", "name_uz", "name_ru", "icon", "sort_order", "product_count")


class ProductSerializer(serializers.ModelSerializer):
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    category_name_uz = serializers.CharField(source="category.name_uz", read_only=True)
    category_name_ru = serializers.CharField(source="category.name_ru", read_only=True)
    discount_percent = serializers.SerializerMethodField()
    available_stock = serializers.SerializerMethodField()
    stock_status = serializers.SerializerMethodField()
    nearest_expiry_date = serializers.SerializerMethodField()
    is_favorited = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "slug",
            "category",
            "category_slug",
            "category_name_uz",
            "category_name_ru",
            "name_uz",
            "name_ru",
            "desc_uz",
            "desc_ru",
            "unit",
            "price",
            "old_price",
            "discount_percent",
            "barcode",
            "sku",
            "is_flash_sale",
            "is_popular",
            "image_url",
            "gallery_urls",
            "nutrition",
            "available_stock",
            "stock_status",
            "nearest_expiry_date",
            "is_favorited",
        )

    def get_discount_percent(self, obj: Product) -> int:
        return obj.discount_percent

    def get_available_stock(self, obj: Product) -> int:
        return obj.available_stock

    def get_stock_status(self, obj: Product) -> str:
        return obj.stock_status

    def get_nearest_expiry_date(self, obj: Product) -> str | None:
        dt = obj.nearest_expiry_date
        return dt.isoformat() if dt else None

    def get_is_favorited(self, obj: Product) -> bool:
        fav_ids = self.context.get("fav_ids")
        if fav_ids is not None:
            return obj.id in fav_ids
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            return obj.favorited_by.filter(user=request.user).exists()
        return False


class StockBatchSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    product_name_uz = serializers.CharField(source="product.name_uz", read_only=True)

    class Meta:
        model = StockBatch
        fields = (
            "id",
            "product_id",
            "product_slug",
            "product_name_uz",
            "quantity",
            "expiry_date",
            "cost_price",
            "batch_code",
            "created_at",
        )


class QuickDiscountSerializer(serializers.Serializer):
    discount_percent = serializers.IntegerField(min_value=1, max_value=90)
    reason = serializers.CharField(max_length=500, allow_blank=False)

    def validate_reason(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError(
                tr("Sabab (reason) kiritilishi shart.", "Необходимо указать причину (reason).")
            )
        return value.strip()


class AdminProductUpdateSerializer(serializers.Serializer):
    price = serializers.IntegerField(min_value=100, required=False)
    old_price = serializers.IntegerField(min_value=100, required=False, allow_null=True)
    cost_price = serializers.IntegerField(min_value=0, required=False)
    barcode = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    sku = serializers.CharField(max_length=64, required=False, allow_blank=True, allow_null=True)
    is_flash_sale = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class AdminStockBatchCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    expiry_date = serializers.DateField()
    cost_price = serializers.IntegerField(min_value=0)
    batch_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    reason = serializers.CharField(max_length=500, allow_blank=False)

    def validate_reason(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError(
                tr("Sabab (reason) kiritilishi shart.", "Необходимо указать причину (reason).")
            )
        return value.strip()


class BannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banner
        fields = (
            "id",
            "title_uz",
            "title_ru",
            "subtitle_uz",
            "subtitle_ru",
            "cta_text_uz",
            "cta_text_ru",
            "cta_url",
            "desktop_image",
            "mobile_image",
            "bg_color",
            "sort_order",
            "starts_at",
            "ends_at",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class BannerWriteSerializer(serializers.ModelSerializer):
    desktop_image_file = serializers.FileField(write_only=True, required=False, allow_null=True)
    mobile_image_file = serializers.FileField(write_only=True, required=False, allow_null=True)
    reason = serializers.CharField(max_length=500, write_only=True, required=False, allow_blank=True, default="")

    class Meta:
        model = Banner
        fields = (
            "title_uz",
            "title_ru",
            "subtitle_uz",
            "subtitle_ru",
            "cta_text_uz",
            "cta_text_ru",
            "cta_url",
            "desktop_image",
            "mobile_image",
            "desktop_image_file",
            "mobile_image_file",
            "bg_color",
            "sort_order",
            "starts_at",
            "ends_at",
            "is_active",
            "reason",
        )

    def validate_cta_url(self, value: str) -> str:
        return validate_safe_cta_url(value)

    def validate_bg_color(self, value: str) -> str:
        return validate_hex_color(value)

    def validate(self, attrs):
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts_at and ends_at and ends_at < starts_at:
            raise serializers.ValidationError(
                {
                    "ends_at": tr(
                        "Tugash vaqti boshlanish vaqtidan oldin bo'lishi mumkin emas.",
                        "Дата окончания не может быть раньше даты начала.",
                    )
                }
            )
        return attrs


class BannerReorderSerializer(serializers.Serializer):
    ordered_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ProductImageUploadSerializer(serializers.Serializer):
    image = serializers.FileField()
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class BundleItemReadSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)
    name_uz = serializers.CharField(source="product.name_uz", read_only=True)
    name_ru = serializers.CharField(source="product.name_ru", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    price = serializers.IntegerField(source="product.price", read_only=True)

    class Meta:
        model = BundleItem
        fields = ("id", "product_id", "name_uz", "name_ru", "unit", "price", "quantity")


class BundleAdminSerializer(serializers.ModelSerializer):
    items = BundleItemReadSerializer(many=True, read_only=True)

    class Meta:
        model = Bundle
        fields = (
            "id",
            "title_uz",
            "title_ru",
            "desc_uz",
            "desc_ru",
            "image",
            "bundle_price",
            "is_active",
            "sort_order",
            "items",
            "created_at",
            "updated_at",
        )


class BundleItemWriteSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class BundleWriteSerializer(serializers.Serializer):
    title_uz = serializers.CharField(max_length=160)
    title_ru = serializers.CharField(max_length=160)
    desc_uz = serializers.CharField(required=False, allow_blank=True, default="")
    desc_ru = serializers.CharField(required=False, allow_blank=True, default="")
    image = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")
    bundle_price = serializers.IntegerField(min_value=0)
    is_active = serializers.BooleanField(required=False, default=True)
    sort_order = serializers.IntegerField(required=False, min_value=0, default=0)
    items = BundleItemWriteSerializer(many=True)
    reason = serializers.CharField(max_length=500, write_only=True, required=False, allow_blank=True, default="")

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError(
                tr(
                    "To'plamda kamida bitta mahsulot bo'lishi kerak.",
                    "В наборе должен быть хотя бы один товар.",
                )
            )
        seen: set[int] = set()
        for entry in items:
            pid = entry["product_id"]
            if pid in seen:
                raise serializers.ValidationError(
                    tr(
                        "Bir mahsulot to'plamda takrorlanmasligi kerak.",
                        "Товар не должен повторяться в наборе.",
                    )
                )
            seen.add(pid)
        existing = set(
            Product.objects.filter(id__in=seen, is_active=True).values_list("id", flat=True)
        )
        if existing != seen:
            raise serializers.ValidationError(
                tr(
                    "Ba'zi mahsulotlar topilmadi yoki faol emas.",
                    "Некоторые товары не найдены или неактивны.",
                )
            )
        return items

    def create(self, validated_data):
        from .services import invalidate_bundles_cache

        items = validated_data.pop("items")
        validated_data.pop("reason", None)
        with transaction.atomic():
            bundle = Bundle.objects.create(**validated_data)
            BundleItem.objects.bulk_create(
                [
                    BundleItem(bundle=bundle, product_id=e["product_id"], quantity=e["quantity"])
                    for e in items
                ]
            )
            invalidate_bundles_cache()
        return bundle

    def update(self, instance, validated_data):
        from .services import invalidate_bundles_cache

        items = validated_data.pop("items", None)
        validated_data.pop("reason", None)
        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            instance.save()
            if items is not None:
                instance.items.all().delete()
                BundleItem.objects.bulk_create(
                    [
                        BundleItem(bundle=instance, product_id=e["product_id"], quantity=e["quantity"])
                        for e in items
                    ]
                )
            invalidate_bundles_cache()
        return instance


class ProductRequestCreateSerializer(serializers.Serializer):
    query_text = serializers.CharField(max_length=200)
    customer_phone = serializers.CharField(required=False, allow_blank=True, max_length=32, default="")
    customer_name = serializers.CharField(required=False, allow_blank=True, max_length=150, default="")

    def validate_query_text(self, value: str) -> str:
        # Strip control characters and collapse whitespace to keep alerts & grouping clean.
        cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", value or "")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError(
                tr("Kamida 2 ta belgi kiriting.", "Введите хотя бы 2 символа.")
            )
        return cleaned[:200]

    def validate_customer_phone(self, value: str) -> str:
        from apps.core.utils import normalize_phone

        clean = (value or "").strip()
        return normalize_phone(clean) if clean else ""


class ProductRequestAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductRequest
        fields = (
            "id",
            "query_text",
            "customer_phone",
            "customer_name",
            "status",
            "count",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "query_text",
            "customer_phone",
            "customer_name",
            "count",
            "created_at",
            "updated_at",
        )


class ProductRequestStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ProductRequest.Status.choices)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
