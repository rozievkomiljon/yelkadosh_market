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


class Banner(models.Model):
    title_uz = models.CharField(max_length=160)
    title_ru = models.CharField(max_length=160)
    subtitle_uz = models.CharField(max_length=300, blank=True, default="")
    subtitle_ru = models.CharField(max_length=300, blank=True, default="")
    cta_text_uz = models.CharField(max_length=64, blank=True, default="")
    cta_text_ru = models.CharField(max_length=64, blank=True, default="")
    cta_url = models.CharField(max_length=300, blank=True, default="/catalog")
    desktop_image = models.CharField(max_length=500, blank=True, default="")
    mobile_image = models.CharField(max_length=500, blank=True, default="")
    bg_color = models.CharField(max_length=32, default="#ECFDF5")
    sort_order = models.PositiveSmallIntegerField(default=0, db_index=True)
    starts_at = models.DateTimeField(null=True, blank=True, db_index=True)
    ends_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_banners"
        ordering = ["sort_order", "id"]

    def save(self, *args, **kwargs):
        from .services import invalidate_banners_cache

        super().save(*args, **kwargs)
        invalidate_banners_cache()

    def delete(self, *args, **kwargs):
        from .services import invalidate_banners_cache

        result = super().delete(*args, **kwargs)
        invalidate_banners_cache()
        return result

    def __str__(self) -> str:
        return self.title_uz


class Bundle(models.Model):
    """Ready-made combo ("Tayyor to'plam") sold at a fixed bundle price."""

    title_uz = models.CharField(max_length=160)
    title_ru = models.CharField(max_length=160)
    desc_uz = models.TextField(blank=True, default="")
    desc_ru = models.TextField(blank=True, default="")
    image = models.CharField(max_length=500, blank=True, default="")
    bundle_price = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=0, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_bundles"
        ordering = ["sort_order", "id"]

    def save(self, *args, **kwargs):
        from .services import invalidate_bundles_cache

        super().save(*args, **kwargs)
        invalidate_bundles_cache()

    def delete(self, *args, **kwargs):
        from .services import invalidate_bundles_cache

        result = super().delete(*args, **kwargs)
        invalidate_bundles_cache()
        return result

    def __str__(self) -> str:
        return self.title_uz


class BundleItem(models.Model):
    bundle = models.ForeignKey(Bundle, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="bundle_items")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "catalog_bundle_items"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["bundle", "product"], name="uniq_bundle_product"),
        ]

    def save(self, *args, **kwargs):
        from .services import invalidate_bundles_cache

        super().save(*args, **kwargs)
        invalidate_bundles_cache()

    def delete(self, *args, **kwargs):
        from .services import invalidate_bundles_cache

        result = super().delete(*args, **kwargs)
        invalidate_bundles_cache()
        return result

    def __str__(self) -> str:
        return f"{self.bundle_id}:{self.product_id} x{self.quantity}"


class ProductRequest(models.Model):
    """Customer demand for a product not found in the catalog ("Topilmagan tovarni so'rash")."""

    class Status(models.TextChoices):
        NEW = "new", "Yangi"
        ORDERED = "ordered", "Buyurtma qilindi"
        STOCKED = "stocked", "Keltirildi"

    query_text = models.CharField(max_length=200)
    query_normalized = models.CharField(max_length=200, db_index=True)
    customer_phone = models.CharField(max_length=32, blank=True, default="")
    customer_name = models.CharField(max_length=150, blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW, db_index=True)
    count = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "catalog_product_requests"
        ordering = ["-count", "-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.query_text} (x{self.count}, {self.status})"


from django.db.models.signals import post_delete, post_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver([post_save, post_delete], sender=Banner)
def _clear_banners_cache_signal(sender, **kwargs):
    from .services import invalidate_banners_cache

    invalidate_banners_cache()


@receiver([post_save, post_delete], sender=Bundle)
@receiver([post_save, post_delete], sender=BundleItem)
def _clear_bundles_cache_signal(sender, **kwargs):
    from .services import invalidate_bundles_cache

    invalidate_bundles_cache()
