from django.urls import path

from .views import AdminAlertsView, AdminDashboardView

urlpatterns = [
    path("admin/dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("admin/alerts/", AdminAlertsView.as_view(), name="admin-alerts"),
]
