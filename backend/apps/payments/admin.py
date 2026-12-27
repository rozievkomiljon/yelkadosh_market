from django.contrib import admin

from .models import PaymentTransaction


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "provider", "external_id", "amount", "state", "paid_at", "created_at")
    list_filter = ("provider", "state")
    search_fields = ("external_id", "order__code")
