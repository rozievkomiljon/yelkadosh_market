from django.contrib import admin

from .models import CreditAccount, CreditTransaction


@admin.register(CreditAccount)
class CreditAccountAdmin(admin.ModelAdmin):
    list_display = ("customer_name", "phone", "credit_limit", "balance", "due_days", "next_due_date", "is_active")
    search_fields = ("customer_name", "phone")
    list_filter = ("is_active",)


@admin.register(CreditTransaction)
class CreditTransactionAdmin(admin.ModelAdmin):
    list_display = ("account", "tx_type", "amount", "balance_after", "payment_method", "created_at")
    list_filter = ("tx_type",)
    readonly_fields = [f.name for f in CreditTransaction._meta.fields]

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
