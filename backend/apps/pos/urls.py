from django.urls import path

from .views import (
    CurrentShiftView,
    OwnerPosPinView,
    PosSaleDetailView,
    PosSaleListCreateView,
    PosSaleRefundView,
    ShiftCloseView,
    ShiftListView,
    ShiftOpenView,
)

urlpatterns = [
    path("owner/pos-pin/", OwnerPosPinView.as_view(), name="owner-pos-pin"),
    path("pos/shifts/current/", CurrentShiftView.as_view(), name="pos-shift-current"),
    path("pos/shifts/", ShiftListView.as_view(), name="pos-shift-list"),
    path("pos/shifts/open/", ShiftOpenView.as_view(), name="pos-shift-open"),
    path("pos/shifts/<int:pk>/close/", ShiftCloseView.as_view(), name="pos-shift-close"),
    path("pos/sales/", PosSaleListCreateView.as_view(), name="pos-sale-list-create"),
    path("pos/sales/<str:code>/", PosSaleDetailView.as_view(), name="pos-sale-detail"),
    path("pos/sales/<str:code>/refund/", PosSaleRefundView.as_view(), name="pos-sale-refund"),
]
