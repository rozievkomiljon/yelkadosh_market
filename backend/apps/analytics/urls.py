from django.urls import path

from .views import (
    AdminAlertsView,
    AdminDashboardView,
    AdminDeadStockView,
    AdminFinanceExportView,
    AdminFinancePnlView,
)

urlpatterns = [
    path("admin/dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("admin/alerts/", AdminAlertsView.as_view(), name="admin-alerts"),
    path("admin/finance/pnl/", AdminFinancePnlView.as_view(), name="admin-finance-pnl"),
    path("admin/finance/dead-stock/", AdminDeadStockView.as_view(), name="admin-finance-dead-stock"),
    path("admin/finance/export/", AdminFinanceExportView.as_view(), name="admin-finance-export"),
]
