from django.contrib import admin

from .models import CashShift, PosPayment, PosSale, PosSaleItem


class PosSaleItemInline(admin.TabularInline):
    model = PosSaleItem
    extra = 0


class PosPaymentInline(admin.TabularInline):
    model = PosPayment
    extra = 0


@admin.register(CashShift)
class CashShiftAdmin(admin.ModelAdmin):
    list_display = ("id", "cashier", "status", "opening_cash", "expected_cash", "actual_cash", "discrepancy", "opened_at")
    list_filter = ("status",)


@admin.register(PosSale)
class PosSaleAdmin(admin.ModelAdmin):
    list_display = ("code", "shift", "cashier", "status", "payment_method", "total", "discount_percent", "created_at")
    list_filter = ("status", "payment_method")
    inlines = [PosSaleItemInline, PosPaymentInline]
