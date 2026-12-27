from django.urls import path

from .views import (
    AdminOrderListView,
    AdminOrderTransitionView,
    OrderCreateView,
    OrderDetailView,
    OrderReorderView,
    PickupSlotListView,
)

urlpatterns = [
    path("pickup-slots/", PickupSlotListView.as_view(), name="pickup-slots"),
    path("orders/", OrderCreateView.as_view(), name="order-create"),
    path("orders/<str:code>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:code>/reorder/", OrderReorderView.as_view(), name="order-reorder"),
    path("admin/orders/", AdminOrderListView.as_view(), name="admin-order-list"),
    path("admin/orders/<str:code>/transition/", AdminOrderTransitionView.as_view(), name="admin-order-transition"),
]
