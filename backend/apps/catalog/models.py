from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Category(models.Model):
    slug = models.SlugField(max_length=80, unique=True)
    name_uz = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    icon = models.CharField(max_length=64, blank=True, default="shopping-basket")
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "catalog_categories"
        ordering = ["sort_order", "id"]
        verbose_name_plural = "Categories"

    def __str__(self) -> str:
        return self.name_uz


class Product(models.Model):
    slug = models.SlugField(max_length=120, unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name_uz = models.CharField(max_length=180)
    name_ru = models.CharField(max_length=180)
    desc_uz = models.TextField(blank=True, default="")
    desc_ru = models.TextField(blank=True, default="")
    unit = models.CharField(max_length=32, default="dona")
    price = models.PositiveIntegerField()
    old_price = models.PositiveIntegerField(null=True, blank=True)
    cost_price = models.PositiveIntegerField(default=0)
    barcode = models.CharField(max_length=64, null=True, blank=True, unique=True, db_index=True)
    sku = models.CharField(max_length=64, null=True, blank=True, unique=True, db_index=True)
    is_flash_sale = models.BooleanField(default=False, db_index=True)
    is_popular = models.BooleanField(default=False, db_index=True)
    image_url = models.CharField(max_length=500, blank=True, default="")
    gallery_urls = models.JSONField(default=list, blank=True)
    nutrition = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_products"
        ordering = ["-is_popular", "id"]

    def save(self, *args, **kwargs):
        if self.barcode is not None:
            cleaned = self.barcode.strip()
            self.barcode = cleaned or None
        if self.sku is not None:
            cleaned = self.sku.strip().upper()
            self.sku = cleaned or None
        super().save(*args, **kwargs)

    @property
    def discount_percent(self) -> int:
        if self.old_price and self.old_price > self.price:
            return round((self.old_price - self.price) / self.old_price * 100)
        return 0

    @property
    def available_stock(self) -> int:
        annotated = getattr(self, "_available_stock", None)
        if annotated is not None:
            return int(annotated)
        today = timezone.localdate()
        total = self.batches.filter(expiry_date__gte=today, quantity__gt=0).aggregate(
            total=Sum("quantity")
        )["total"]
        return int(total or 0)

    @property
    def stock_status(self) -> str:
        qty = self.available_stock
        if qty <= 0:
            return "out_of_stock"
        if qty <= getattr(settings, "LOW_STOCK_THRESHOLD", 5):
            return "low_stock"
        return "in_stock"

    @property
    def nearest_expiry_date(self):
        if hasattr(self, "_nearest_expiry_date"):
            return self._nearest_expiry_date
        today = timezone.localdate()
        batch = (
            self.batches.filter(expiry_date__gte=today, quantity__gt=0)
            .order_by("expiry_date", "id")
            .first()
        )
        return batch.expiry_date if batch else None

    def __str__(self) -> str:
        return self.name_uz


class StockBatch(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="batches")
    quantity = models.PositiveIntegerField()
    expiry_date = models.DateField(db_index=True)
    cost_price = models.PositiveIntegerField(default=0)
    batch_code = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "catalog_stock_batches"
        ordering = ["expiry_date", "id"]

    def __str__(self) -> str:
        return f"{self.product.slug} x{self.quantity} exp={self.expiry_date}"


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "catalog_favorites"
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="uniq_favorite_user_product"),
        ]

    def __str__(self) -> str:
        return f"{self.user_id}:{self.product_id}"
