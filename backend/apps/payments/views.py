from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.exceptions import ConflictError, LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.utils import normalize_order_code
from apps.orders.models import Order

from .adapters import ClickAdapter, PaymeAdapter, SandboxAdapter


def _resolve_adapter(provider: str):
    clean = (provider or "").strip().lower()
    if clean == "click":
        return ClickAdapter()
    if clean == "payme":
        return PaymeAdapter()
    if clean == "sandbox":
        if not getattr(settings, "PAYMENT_SANDBOX", False):
            raise LocalizedBadRequest(
                tr("Sandbox to'lov o'chirilgan.", "Песочница платежей отключена.")
            )
        return SandboxAdapter()
    if getattr(settings, "PAYMENT_SANDBOX", False):
        return SandboxAdapter()
    if getattr(settings, "CLICK_SECRET_KEY", ""):
        return ClickAdapter()
    if getattr(settings, "PAYME_MERCHANT_KEY", ""):
        return PaymeAdapter()
    raise LocalizedBadRequest(
        tr("Onlayn to'lov provayderi sozlanmagan.", "Провайдер онлайн-оплаты не настроен.")
    )


class OrderPaymentInitiateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, code: str):
        if not getattr(settings, "ONLINE_PAYMENTS_ENABLED", False):
            return Response(
                {
                    "detail": tr(
                        "Onlayn to'lovlar hozircha o'chirilgan. Iltimos, do'konda naqd yoki karta bilan to'lang.",
                        "Онлайн-оплата временно отключена. Пожалуйста, оплатите при самовывозе.",
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        norm = normalize_order_code(code)
        token = (request.data.get("tracking_token") or request.query_params.get("token") or "").strip()
        order = Order.objects.filter(code=norm).first()
        if not order:
            raise LocalizedNotFound(tr("Buyurtma topilmadi.", "Заказ не найден."))

        # Allow owner/staff, matching order user, or valid tracking token.
        is_owner_user = (
            request.user
            and request.user.is_authenticated
            and (request.user.role in ("staff", "owner") or order.user_id == request.user.id)
        )
        if not is_owner_user and token != order.tracking_token:
            return Response(
                {"detail": tr("Ruxsat yo'q.", "Доступ запрещён.")},
                status=status.HTTP_403_FORBIDDEN,
            )

        if order.payment_status == Order.PaymentStatus.PAID:
            raise ConflictError(tr("Bu buyurtma allaqachon to'langan.", "Этот заказ уже оплачен."))
        if order.status == Order.Status.CANCELLED:
            raise ConflictError(tr("Bekor qilingan buyurtmani to'lab bo'lmaydi.", "Нельзя оплатить отменённый заказ."))

        adapter = _resolve_adapter(request.data.get("provider", ""))
        return Response(adapter.create_checkout(order))


class ClickWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_webhook"

    def post(self, request):
        body, http_status = ClickAdapter().handle_webhook(request)
        return Response(body, status=http_status)


class PaymeWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_webhook"

    def post(self, request):
        body, http_status = PaymeAdapter().handle_webhook(request)
        return Response(body, status=http_status)


class SandboxWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_webhook"

    def post(self, request):
        body, http_status = SandboxAdapter().handle_webhook(request)
        return Response(body, status=http_status)
