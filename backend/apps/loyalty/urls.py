from django.urls import path

from .views import PromoValidateView

urlpatterns = [
    path("promos/validate/", PromoValidateView.as_view(), name="promo-validate"),
]
