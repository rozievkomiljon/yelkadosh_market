from rest_framework import serializers

from apps.core.i18n import tr
from apps.core.utils import normalize_phone

from .models import Order, OrderItem, PickupSlot
from .services import get_pickup_slot_current_orders


class PickupSlotSerializer(serializers.ModelSerializer):
    current_orders = serializers.SerializerMethodField()
    is_available = serializers.SerializerMethodField()
    start_time = serializers.SerializerMethodField()
    end_time = serializers.SerializerMethodField()

    class Meta:
        model = PickupSlot
        fields = (
            "id",
            "code",
            "label_uz",
            "label_ru",
            "start_time",
            "end_time",
            "max_orders",
            "current_orders",
            "is_express",
            "is_available",
        )

    def _current(self, obj: PickupSlot) -> int:
        cache = self.context.setdefault("_slot_counts", {})
        if obj.id not in cache:
            cache[obj.id] = get_pickup_slot_current_orders(obj)
        return cache[obj.id]

    def get_current_orders(self, obj: PickupSlot) -> int:
        return self._current(obj)

    def get_is_available(self, obj: PickupSlot) -> bool:
        return obj.is_active and self._current(obj) < obj.max_orders

    def get_start_time(self, obj: PickupSlot) -> str:
        return obj.start_time.strftime("%H:%M")

    def get_end_time(self, obj: PickupSlot) -> str:
        return obj.end_time.strftime("%H:%M")


class OrderItemSerializer(serializers.ModelSerializer):
    product_slug = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product_id",
            "product_slug",
            "product_name_uz",
            "product_name_ru",
            "unit",
            "image_url",
            "unit_price",
            "quantity",
            "line_total",
        )

    def get_product_slug(self, obj: OrderItem) -> str | None:
        return obj.product.slug if obj.product_id and obj.product else None


class OrderSerializer(serializers.ModelSerializer):
    status_label_uz = serializers.CharField(read_only=True)
    status_label_ru = serializers.CharField(read_only=True)
    pickup_slot_label_uz = serializers.CharField(source="pickup_slot.label_uz", read_only=True)
    pickup_slot_label_ru = serializers.CharField(source="pickup_slot.label_ru", read_only=True)
    qr_payload = serializers.CharField(read_only=True)
    telegram_deep_link = serializers.CharField(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "code",
            "tracking_token",
            "status",
            "status_label_uz",
            "status_label_ru",
            "payment_method",
            "payment_status",
            "customer_name",
            "customer_phone",
            "note",
            "pickup_slot",
            "pickup_slot_label_uz",
            "pickup_slot_label_ru",
            "subtotal",
            "promo_code",
            "promo_discount",
            "cashback_used",
            "cashback_earned",
            "total",
            "cancel_reason",
            "qr_payload",
            "telegram_deep_link",
            "telegram_subscribed",
            "items",
            "created_at",
            "updated_at",
        )


class OrderCreateItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=999)


class OrderCreateSerializer(serializers.Serializer):
    items = OrderCreateItemSerializer(many=True, allow_empty=False)
    pickup_slot_id = serializers.IntegerField(min_value=1)
    customer_name = serializers.CharField(max_length=150)
    customer_phone = serializers.CharField(max_length=32)
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices, default=Order.PaymentMethod.PICKUP)
    promo_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    use_cashback = serializers.BooleanField(required=False, default=False)
    note = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")

    def validate_customer_phone(self, value: str) -> str:
        normalized = normalize_phone(value)
        if len(normalized) < 10:
            raise serializers.ValidationError(
                tr("Telefon raqami noto'g'ri kiritilgan.", "Некорректный номер телефона.")
            )
        return normalized


class OrderTransitionSerializer(serializers.Serializer):
    target_status = serializers.ChoiceField(choices=Order.Status.choices)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
