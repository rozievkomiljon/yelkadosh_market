from django.urls import path

from .views import (
    CreditAccountAdjustView,
    CreditAccountDetailView,
    CreditAccountListCreateView,
    CreditAccountRepayView,
    CreditAccountTransactionsView,
)

urlpatterns = [
    path("admin/nasiya/accounts/", CreditAccountListCreateView.as_view(), name="nasiya-account-list-create"),
    path("admin/nasiya/accounts/<int:pk>/", CreditAccountDetailView.as_view(), name="nasiya-account-detail"),
    path("admin/nasiya/accounts/<int:pk>/transactions/", CreditAccountTransactionsView.as_view(), name="nasiya-account-transactions"),
    path("admin/nasiya/accounts/<int:pk>/repay/", CreditAccountRepayView.as_view(), name="nasiya-account-repay"),
    path("admin/nasiya/accounts/<int:pk>/adjust/", CreditAccountAdjustView.as_view(), name="nasiya-account-adjust"),
]
