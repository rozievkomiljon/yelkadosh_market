from django.contrib import admin

from .models import Order, OrderItem, OrderItemBatch, OrderSequence, PickupSlot


@admin.register(PickupSlot)
class PickupSlotAdmin(admin.ModelAdmin):
    list_display = ("id", "code", "label_uz", "start_time", "end_time", "max_orders", "is_express", "is_active")
    list_editable = ("max_orders", "is_active")


@admin.register(OrderSequence)
class OrderSequenceAdmin(admin.ModelAdmin):
    list_display = ("name", "last_number")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product", "product_name_uz", "unit_price", "quantity", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("code", "status", "customer_name", "customer_phone", "pickup_slot", "total", "payment_status", "created_at")
    list_filter = ("status", "payment_method", "payment_status", "pickup_slot")
    search_fields = ("code", "customer_name", "customer_phone")
    inlines = [OrderItemInline]


@admin.register(OrderItemBatch)
class OrderItemBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "order_item", "batch", "qty_reserved", "released")
    list_filter = ("released",)
