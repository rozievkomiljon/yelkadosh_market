from django.urls import path

from .views import (
    InternalBotCashbackView,
    InternalBotCatalogView,
    InternalBotLinkView,
    InternalBotOrderDraftView,
    InternalBotOrderTransitionView,
    InternalBotOwnerNasiyaView,
    InternalBotOwnerProfitView,
    InternalBotOwnerShiftView,
    InternalBotOwnerTodayView,
)

urlpatterns = [
    path("link/", InternalBotLinkView.as_view(), name="internal-bot-link"),
    path("catalog/", InternalBotCatalogView.as_view(), name="internal-bot-catalog"),
    path("cashback/", InternalBotCashbackView.as_view(), name="internal-bot-cashback"),
    path("orders/draft/", InternalBotOrderDraftView.as_view(), name="internal-bot-order-draft"),
    path("orders/<str:code>/transition/", InternalBotOrderTransitionView.as_view(), name="internal-bot-order-transition"),
    path("owner/today/", InternalBotOwnerTodayView.as_view(), name="internal-bot-owner-today"),
    path("owner/shift/", InternalBotOwnerShiftView.as_view(), name="internal-bot-owner-shift"),
    path("owner/nasiya/", InternalBotOwnerNasiyaView.as_view(), name="internal-bot-owner-nasiya"),
    path("owner/profit/", InternalBotOwnerProfitView.as_view(), name="internal-bot-owner-profit"),
]
