from django.contrib import admin

from .models import Banner, Category, Favorite, Product, StockBatch


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "name_uz", "name_ru", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    prepopulated_fields = {"slug": ("name_uz",)}


class StockBatchInline(admin.TabularInline):
    model = StockBatch
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "name_uz", "category", "price", "old_price", "is_flash_sale", "is_popular", "is_active")
    list_filter = ("category", "is_flash_sale", "is_popular", "is_active")
    search_fields = ("slug", "name_uz", "name_ru")
    inlines = [StockBatchInline]


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "quantity", "expiry_date", "cost_price", "created_at")
    list_filter = ("expiry_date",)
    search_fields = ("product__name_uz", "product__slug")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "product", "created_at")


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ("id", "title_uz", "sort_order", "is_active", "starts_at", "ends_at", "bg_color")
    list_editable = ("sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("title_uz", "title_ru", "cta_url")
