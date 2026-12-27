from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class CashShift(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Ochiq"
        CLOSED = "closed", "Yopilgan"

    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cash_shifts",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN, db_index=True)
    opening_cash = models.PositiveBigIntegerField(default=0)
    expected_cash = models.BigIntegerField(default=0)
    actual_cash = models.PositiveBigIntegerField(null=True, blank=True)
    discrepancy = models.BigIntegerField(default=0)
    cash_sales_total = models.PositiveBigIntegerField(default=0)
    card_sales_total = models.PositiveBigIntegerField(default=0)
    nasiya_sales_total = models.PositiveBigIntegerField(default=0)
    cash_repayments_total = models.PositiveBigIntegerField(default=0)
    refunds_total = models.PositiveBigIntegerField(default=0)
    cash_refunds_total = models.PositiveBigIntegerField(default=0)
    opened_at = models.DateTimeField(default=timezone.now, db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="closed_cash_shifts",
    )
    close_note = models.TextField(blank=True, default="")

    class Meta:
        db_table = "pos_cash_shifts"
        ordering = ["-opened_at", "-id"]

    def compute_expected_cash(self) -> int:
        return (
            int(self.opening_cash)
            + int(self.cash_sales_total)
            + int(self.cash_repayments_total)
            - int(self.cash_refunds_total)
        )

    def __str__(self) -> str:
        return f"Shift #{self.id} ({self.cashier_id}, {self.status})"


class PosSale(models.Model):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Yakunlangan"
        REFUNDED = "refunded", "Qaytarilgan"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Naqd"
        CARD = "card", "Karta"
        NASIYA = "nasiya", "Nasiya"
        SPLIT = "split", "Aralash"

    code = models.CharField(max_length=24, unique=True, db_index=True)
    shift = models.ForeignKey(CashShift, on_delete=models.PROTECT, related_name="sales")
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pos_sales",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="customer_pos_sales",
    )
    credit_account = models.ForeignKey(
        "nasiya.CreditAccount",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pos_sales",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COMPLETED, db_index=True)
    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    subtotal = models.PositiveBigIntegerField(default=0)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.PositiveBigIntegerField(default=0)
    discount_override_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_pos_discounts",
    )
    override_reason = models.TextField(blank=True, default="")
    total = models.PositiveBigIntegerField(default=0)
    tendered_total = models.PositiveBigIntegerField(default=0)
    change_amount = models.PositiveBigIntegerField(default=0)
    refund_reason = models.TextField(blank=True, default="")
    refunded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="refunded_pos_sales",
    )
    refunded_at = models.DateTimeField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=128, null=True, blank=True, unique=True, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "pos_sales"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.code} ({self.status}, {self.total})"


class PosSaleItem(models.Model):
    sale = models.ForeignKey(PosSale, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "catalog.Product",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pos_sale_items",
    )
    product_name_uz = models.CharField(max_length=180)
    product_name_ru = models.CharField(max_length=180)
    barcode = models.CharField(max_length=64, blank=True, default="")
    unit = models.CharField(max_length=32, default="dona")
    unit_price = models.PositiveIntegerField()
    cost_price_snapshot = models.PositiveIntegerField(default=0)
    quantity = models.PositiveIntegerField()
    line_total = models.PositiveBigIntegerField()

    class Meta:
        db_table = "pos_sale_items"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.sale.code}: {self.product_name_uz} x{self.quantity}"


class PosSaleBatch(models.Model):
    sale_item = models.ForeignKey(PosSaleItem, on_delete=models.CASCADE, related_name="batch_allocations")
    batch = models.ForeignKey(
        "catalog.StockBatch",
        on_delete=models.PROTECT,
        related_name="pos_allocations",
    )
    qty_deducted = models.PositiveIntegerField()
    released = models.BooleanField(default=False)

    class Meta:
        db_table = "pos_sale_batches"
        ordering = ["id"]


class PosPayment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Naqd"
        CARD = "card", "Karta"
        NASIYA = "nasiya", "Nasiya"

    sale = models.ForeignKey(PosSale, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=16, choices=Method.choices)
    amount = models.PositiveBigIntegerField()
    tendered_amount = models.PositiveBigIntegerField(default=0)
    change_amount = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pos_payments"
        ordering = ["id"]
