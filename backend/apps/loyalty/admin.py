from django.contrib import admin

from .models import CashbackTransaction, PromoCode


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "discount_percent", "min_subtotal", "max_discount", "is_active", "valid_until")
    list_filter = ("is_active",)
    search_fields = ("code",)


@admin.register(CashbackTransaction)
class CashbackTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "tx_type", "amount", "balance_after", "order", "note", "created_at")
    list_filter = ("tx_type",)
    readonly_fields = ("user", "tx_type", "amount", "balance_after", "order", "note", "created_at")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
