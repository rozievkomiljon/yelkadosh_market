from django.urls import path

from .views import (
    ClickWebhookView,
    OrderPaymentInitiateView,
    PaymeWebhookView,
    SandboxWebhookView,
)

urlpatterns = [
    path("payments/orders/<str:code>/initiate/", OrderPaymentInitiateView.as_view(), name="payment-order-initiate"),
    path("payments/click/webhook/", ClickWebhookView.as_view(), name="payment-click-webhook"),
    path("payments/payme/webhook/", PaymeWebhookView.as_view(), name="payment-payme-webhook"),
    path("payments/sandbox/webhook/", SandboxWebhookView.as_view(), name="payment-sandbox-webhook"),
]
