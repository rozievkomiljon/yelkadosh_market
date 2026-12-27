from django.urls import path

from .views import (
    InternalBotCashbackView,
    InternalBotCatalogView,
    InternalBotLinkView,
    InternalBotOrderTransitionView,
    InternalBotOwnerTodayView,
)

urlpatterns = [
    path("link/", InternalBotLinkView.as_view(), name="internal-bot-link"),
    path("catalog/", InternalBotCatalogView.as_view(), name="internal-bot-catalog"),
    path("cashback/", InternalBotCashbackView.as_view(), name="internal-bot-cashback"),
    path("orders/<str:code>/transition/", InternalBotOrderTransitionView.as_view(), name="internal-bot-order-transition"),
    path("owner/today/", InternalBotOwnerTodayView.as_view(), name="internal-bot-owner-today"),
]
