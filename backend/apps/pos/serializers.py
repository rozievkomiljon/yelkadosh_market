from rest_framework import serializers

from .models import CashShift, PosPayment, PosSale, PosSaleItem


class CashShiftSerializer(serializers.ModelSerializer):
    cashier_name = serializers.SerializerMethodField()
    closed_by_name = serializers.SerializerMethodField()
    sales_count = serializers.SerializerMethodField()
    expected_cash = serializers.SerializerMethodField()

    class Meta:
        model = CashShift
        fields = (
            "id",
            "cashier",
            "cashier_name",
            "status",
            "opening_cash",
            "expected_cash",
            "actual_cash",
            "discrepancy",
            "cash_sales_total",
            "card_sales_total",
            "nasiya_sales_total",
            "cash_repayments_total",
            "refunds_total",
            "cash_refunds_total",
            "sales_count",
            "opened_at",
            "closed_at",
            "closed_by_name",
            "close_note",
        )

    def get_cashier_name(self, obj: CashShift) -> str:
        return obj.cashier.full_name or obj.cashier.phone

    def get_closed_by_name(self, obj: CashShift) -> str:
        if obj.closed_by:
            return obj.closed_by.full_name or obj.closed_by.phone
        return ""

    def get_sales_count(self, obj: CashShift) -> int:
        annotated = getattr(obj, "_sales_count", None)
        if annotated is not None:
            return int(annotated)
        return obj.sales.count()

    def get_expected_cash(self, obj: CashShift) -> int:
        if obj.status == CashShift.Status.CLOSED:
            return int(obj.expected_cash)
        return obj.compute_expected_cash()


class ShiftOpenSerializer(serializers.Serializer):
    opening_cash = serializers.IntegerField(min_value=0, default=0)


class ShiftCloseSerializer(serializers.Serializer):
    actual_cash = serializers.IntegerField(min_value=0)
    close_note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class PosSaleItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PosSaleItem
        fields = (
            "id",
            "product",
            "product_name_uz",
            "product_name_ru",
            "barcode",
            "unit",
            "unit_price",
            "quantity",
            "line_total",
        )


class PosPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PosPayment
        fields = ("id", "method", "amount", "tendered_amount", "change_amount", "created_at")


class PosSaleSerializer(serializers.ModelSerializer):
    cashier_name = serializers.SerializerMethodField()
    override_by_name = serializers.SerializerMethodField()
    refunded_by_name = serializers.SerializerMethodField()
    items = PosSaleItemSerializer(many=True, read_only=True)
    payments = PosPaymentSerializer(many=True, read_only=True)

    class Meta:
        model = PosSale
        fields = (
            "id",
            "code",
            "shift",
            "cashier",
            "cashier_name",
            "customer",
            "status",
            "payment_method",
            "subtotal",
            "discount_percent",
            "discount_amount",
            "override_by_name",
            "override_reason",
            "total",
            "tendered_total",
            "change_amount",
            "refund_reason",
            "refunded_by_name",
            "refunded_at",
            "created_at",
            "items",
            "payments",
        )

    def get_cashier_name(self, obj: PosSale) -> str:
        return obj.cashier.full_name or obj.cashier.phone

    def get_override_by_name(self, obj: PosSale) -> str:
        if obj.discount_override_by:
            return obj.discount_override_by.full_name or obj.discount_override_by.phone
        return ""

    def get_refunded_by_name(self, obj: PosSale) -> str:
        if obj.refunded_by:
            return obj.refunded_by.full_name or obj.refunded_by.phone
        return ""


class PosSaleItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class PosPaymentInputSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PosPayment.Method.choices)
    amount = serializers.IntegerField(min_value=1)
    tendered_amount = serializers.IntegerField(min_value=0, required=False, default=0)


class PosSaleCreateSerializer(serializers.Serializer):
    items = PosSaleItemInputSerializer(many=True, allow_empty=False)
    payments = PosPaymentInputSerializer(many=True, allow_empty=False)
    discount_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=90, default=0)
    owner_pin = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    override_reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    customer_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    credit_account_id = serializers.IntegerField(required=False, allow_null=True, default=None)


class PosSaleRefundSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, allow_blank=False)
    owner_pin = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class OwnerPinSetSerializer(serializers.Serializer):
    pin = serializers.CharField(min_length=4, max_length=12)

    def validate_pin(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.isdigit():
            raise serializers.ValidationError("PIN faqat raqamlardan iborat bo'lishi kerak.")
        return cleaned
