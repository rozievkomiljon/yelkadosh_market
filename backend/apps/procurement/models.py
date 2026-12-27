from django.conf import settings
from django.db import models
from django.utils import timezone


class Supplier(models.Model):
    name = models.CharField(max_length=180, unique=True)
    phone = models.CharField(max_length=32, blank=True, default="")
    contact_person = models.CharField(max_length=150, blank=True, default="")
    address = models.CharField(max_length=300, blank=True, default="")
    tax_id = models.CharField(max_length=64, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_suppliers"
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return self.name


class GoodsReceipt(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Qoralama"
        POSTED = "posted", "Qabul qilindi"

    code = models.CharField(max_length=24, unique=True, db_index=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="goods_receipts")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    invoice_number = models.CharField(max_length=80, blank=True, default="")
    total_cost = models.PositiveBigIntegerField(default=0)
    note = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_receipts",
    )
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="posted_receipts",
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "procurement_goods_receipts"
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.code} ({self.supplier.name}, {self.status})"


class GoodsReceiptItem(models.Model):
    receipt = models.ForeignKey(GoodsReceipt, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="receipt_items")
    quantity = models.PositiveIntegerField()
    cost_price = models.PositiveIntegerField()
    expiry_date = models.DateField()
    batch_code = models.CharField(max_length=64, blank=True, default="")
    stock_batch = models.ForeignKey(
        "catalog.StockBatch",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="receipt_items",
    )

    class Meta:
        db_table = "procurement_goods_receipt_items"
        ordering = ["id"]

    @property
    def line_total(self) -> int:
        return int(self.quantity) * int(self.cost_price)

    def __str__(self) -> str:
        return f"{self.receipt.code}: {self.product.slug} x{self.quantity}"
