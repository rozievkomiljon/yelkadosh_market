import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_tracking_token() -> str:
    return uuid.uuid4().hex


class PickupSlot(models.Model):
    code = models.CharField(max_length=32, unique=True)
    label_uz = models.CharField(max_length=80)
    label_ru = models.CharField(max_length=80)
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_orders = models.PositiveIntegerField(default=20)
    is_express = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "orders_pickup_slots"
        ordering = ["-is_express", "start_time", "id"]

    def __str__(self) -> str:
        return self.label_uz


class OrderSequence(models.Model):
    name = models.CharField(max_length=32, primary_key=True)
    last_number = models.PositiveIntegerField(default=100)

    class Meta:
        db_table = "orders_sequence"

    def __str__(self) -> str:
        return f"{self.name}: {self.last_number}"


class Order(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "received", "Qabul qilindi"
        PREPARING = "preparing", "Yig'ilmoqda"
        READY = "ready", "Olib ketishga tayyor"
        COMPLETED = "completed", "Topshirildi"
        CANCELLED = "cancelled", "Bekor qilindi"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Olib ketishda naqd"
        CARD = "card", "Olib ketishda karta"
        NASIYA = "nasiya", "Nasiya (qarzga)"
        PICKUP = "pickup", "Do'konda to'lov"
        ONLINE = "online", "Onlayn to'lov"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        PAID = "paid", "To'langan"
        REFUNDED = "refunded", "Qaytarilgan"

    STATUS_LABELS_UZ = {
        Status.RECEIVED: "Qabul qilindi",
        Status.PREPARING: "Yig'ilmoqda",
        Status.READY: "Olib ketishga tayyor",
        Status.COMPLETED: "Topshirildi",
        Status.CANCELLED: "Bekor qilindi",
    }
    STATUS_LABELS_RU = {
        Status.RECEIVED: "Принят",
        Status.PREPARING: "Собирается",
        Status.READY: "Готов к выдаче",
        Status.COMPLETED: "Выдан",
        Status.CANCELLED: "Отменён",
    }

    code = models.CharField(max_length=24, unique=True, db_index=True)
    tracking_token = models.CharField(max_length=64, unique=True, default=generate_tracking_token)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="orders",
    )
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=32)
    pickup_slot = models.ForeignKey(PickupSlot, on_delete=models.PROTECT, related_name="orders")
    pickup_date = models.DateField(null=True, blank=True, db_index=True)
    credit_account = models.ForeignKey(
        "nasiya.CreditAccount",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="orders",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RECEIVED, db_index=True)
    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    payment_status = models.CharField(max_length=16, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    note = models.TextField(blank=True, default="")
    promo_code = models.CharField(max_length=32, blank=True, default="")
    subtotal = models.PositiveIntegerField(default=0)
    promo_discount = models.PositiveIntegerField(default=0)
    cashback_used = models.PositiveIntegerField(default=0)
    cashback_earned = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    cancel_reason = models.TextField(blank=True, default="")
    idempotency_key = models.CharField(max_length=128, null=True, blank=True, unique=True, db_index=True)
    telegram_chat_id = models.BigIntegerField(null=True, blank=True)
    telegram_subscribed = models.BooleanField(default=False)
    stock_released = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "orders_orders"
        ordering = ["-created_at", "-id"]

    @property
    def status_label_uz(self) -> str:
        return self.STATUS_LABELS_UZ.get(self.status, self.status)

    @property
    def status_label_ru(self) -> str:
        return self.STATUS_LABELS_RU.get(self.status, self.status)

    @property
    def qr_payload(self) -> str:
        return f"{self.code}|{self.tracking_token}"

    @property
    def telegram_deep_link(self) -> str:
        bot_username = getattr(settings, "BOT_USERNAME", "yelkadosh_market_bot").lstrip("@")
        clean_code = self.code.lstrip("#")
        return f"https://t.me/{bot_username}?start=order_{clean_code}"

    def __str__(self) -> str:
        return f"{self.code} ({self.status})"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="order_items",
    )
    product_name_uz = models.CharField(max_length=180)
    product_name_ru = models.CharField(max_length=180)
    unit = models.CharField(max_length=32, default="dona")
    image_url = models.CharField(max_length=500, blank=True, default="")
    unit_price = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField()
    line_total = models.PositiveIntegerField()

    class Meta:
        db_table = "orders_order_items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.order.code}: {self.product_name_uz} x{self.quantity}"


class OrderItemBatch(models.Model):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name="batch_allocations")
    batch = models.ForeignKey(
        "catalog.StockBatch",
        on_delete=models.PROTECT,
        related_name="order_allocations",
    )
    qty_reserved = models.PositiveIntegerField()
    released = models.BooleanField(default=False)

    class Meta:
        db_table = "orders_order_item_batches"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"item={self.order_item_id} batch={self.batch_id} qty={self.qty_reserved} rel={self.released}"
