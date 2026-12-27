from django.contrib import admin

from .models import GoodsReceipt, GoodsReceiptItem, Supplier


class GoodsReceiptItemInline(admin.TabularInline):
    model = GoodsReceiptItem
    extra = 0


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "contact_person", "is_active")
    search_fields = ("name", "phone", "contact_person")


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = ("code", "supplier", "status", "total_cost", "created_at", "posted_at")
    list_filter = ("status",)
    inlines = [GoodsReceiptItemInline]
