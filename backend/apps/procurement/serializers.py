from rest_framework import serializers

from apps.core.utils import normalize_phone

from .models import GoodsReceipt, GoodsReceiptItem, Supplier


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = (
            "id",
            "name",
            "phone",
            "contact_person",
            "address",
            "tax_id",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_phone(self, value: str) -> str:
        return normalize_phone(value) if value else ""


class GoodsReceiptItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)
    product_name_uz = serializers.CharField(source="product.name_uz", read_only=True)
    product_name_ru = serializers.CharField(source="product.name_ru", read_only=True)
    product_barcode = serializers.CharField(source="product.barcode", read_only=True)
    product_unit = serializers.CharField(source="product.unit", read_only=True)
    line_total = serializers.IntegerField(read_only=True)

    class Meta:
        model = GoodsReceiptItem
        fields = (
            "id",
            "product_id",
            "product_name_uz",
            "product_name_ru",
            "product_barcode",
            "product_unit",
            "quantity",
            "cost_price",
            "expiry_date",
            "batch_code",
            "stock_batch",
            "line_total",
        )


class GoodsReceiptItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    cost_price = serializers.IntegerField(min_value=0)
    expiry_date = serializers.DateField()
    batch_code = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class GoodsReceiptSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    created_by_name = serializers.SerializerMethodField()
    posted_by_name = serializers.SerializerMethodField()
    items = GoodsReceiptItemSerializer(many=True, read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = (
            "id",
            "code",
            "supplier",
            "supplier_name",
            "status",
            "invoice_number",
            "total_cost",
            "note",
            "created_by",
            "created_by_name",
            "posted_by",
            "posted_by_name",
            "posted_at",
            "created_at",
            "updated_at",
            "items",
        )

    def get_created_by_name(self, obj: GoodsReceipt) -> str:
        if obj.created_by:
            return obj.created_by.full_name or obj.created_by.phone
        return ""

    def get_posted_by_name(self, obj: GoodsReceipt) -> str:
        if obj.posted_by:
            return obj.posted_by.full_name or obj.posted_by.phone
        return ""


class GoodsReceiptCreateUpdateSerializer(serializers.Serializer):
    supplier_id = serializers.IntegerField()
    invoice_number = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    items = GoodsReceiptItemInputSerializer(many=True, allow_empty=False)


class GoodsReceiptPostSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
