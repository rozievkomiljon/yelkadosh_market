from rest_framework import serializers

from apps.core.i18n import tr

from .models import Category, Product, StockBatch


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
