from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    LoginView,
    LogoutView,
    MeCashbackView,
    MeFavoritesListView,
    MeFavoriteToggleView,
    MeOrdersView,
    MeTopItemsView,
    MeView,
    OTPRequestView,
    OTPVerifyView,
    RegisterView,
)

urlpatterns = [
    path("auth/otp/request/", OTPRequestView.as_view(), name="auth-otp-request"),
    path("auth/otp/verify/", OTPVerifyView.as_view(), name="auth-otp-verify"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="auth-token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="me"),
    path("me/cashback/", MeCashbackView.as_view(), name="me-cashback"),
    path("me/favorites/", MeFavoritesListView.as_view(), name="me-favorites"),
    path("me/favorites/<int:product_id>/", MeFavoriteToggleView.as_view(), name="me-favorite-toggle"),
    path("me/orders/", MeOrdersView.as_view(), name="me-orders"),
    path("accounts/top-items/", MeTopItemsView.as_view(), name="accounts-top-items"),
]
