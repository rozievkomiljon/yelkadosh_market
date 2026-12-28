import secrets
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.catalog.models import Favorite, Product
from apps.catalog.serializers import ProductSerializer
from apps.catalog.services import annotate_products_queryset
from apps.core.exceptions import LocalizedBadRequest
from apps.core.i18n import tr
from apps.loyalty.models import CashbackTransaction
from apps.loyalty.serializers import CashbackTransactionSerializer
from apps.orders.models import Order, OrderItem
from apps.orders.serializers import OrderSerializer

from .models import OTPRequest, User
from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    RegisterSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
)


def _issue_tokens(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    refresh["phone"] = user.phone
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


class OTPRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_request"

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]

        code = f"{secrets.randbelow(900000) + 100000:06d}"
        OTPRequest.objects.create(
            phone=phone,
            code=code,
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        payload = {
            "detail": tr(
                "Tasdiqlash kodi telefoningizga yuborildi.",
                "Код подтверждения отправлен на ваш телефон.",
            )
        }
        if settings.DEBUG:
            payload["dev_code"] = code
        return Response(payload, status=status.HTTP_200_OK)


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp_verify"

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]
        code = serializer.validated_data["code"].strip()
        full_name = serializer.validated_data.get("full_name", "").strip()

        otp = (
            OTPRequest.objects.filter(phone=phone, is_used=False)
            .order_by("-created_at")
            .first()
        )
        if not otp or otp.is_expired():
            raise LocalizedBadRequest(
                tr("Tasdiqlash kodi muddati tugagan yoki topilmadi.", "Код подтверждения истёк или не найден.")
            )
        if otp.attempts >= 5:
            raise LocalizedBadRequest(
                tr("Juda ko'p noto'g'ri urinish. Yangi kod so'rang.", "Слишком много неверных попыток. Запросите новый код.")
            )
        if otp.code != code:
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            raise LocalizedBadRequest(
                tr("Tasdiqlash kodi noto'g'ri.", "Неверный код подтверждения.")
            )

        otp.is_used = True
        otp.save(update_fields=["is_used"])

        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={
                "full_name": full_name,
                "role": User.Role.CUSTOMER,
                "is_verified": True,
                "is_active": True,
                "auth_provider": User.AuthProvider.OTP,
                "language": getattr(request, "lang", "uz"),
            },
        )
        if not created:
            update_fields = []
            if not user.is_verified:
                user.is_verified = True
                update_fields.append("is_verified")
            if full_name and not user.full_name:
                user.full_name = full_name
                update_fields.append("full_name")
            if update_fields:
                user.save(update_fields=update_fields)

        return Response(_issue_tokens(user), status=status.HTTP_200_OK)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]
        password = serializer.validated_data["password"]

        user = User.objects.filter(phone=phone).first()
        if not user or not user.check_password(password):
            return Response(
                {"detail": tr("Telefon raqami yoki parol noto'g'ri.", "Неверный номер телефона или пароль.")},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {"detail": tr("Hisob faol emas.", "Аккаунт деактивирован.")},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(_issue_tokens(user), status=status.HTTP_200_OK)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.create_user(
            phone=serializer.validated_data["phone"],
            password=serializer.validated_data["password"],
            full_name=serializer.validated_data["full_name"].strip(),
            role=User.Role.CUSTOMER,
            is_verified=True,
            is_active=True,
            auth_provider=User.AuthProvider.LOCAL,
            language=getattr(request, "lang", "uz"),
        )
        return Response(_issue_tokens(user), status=status.HTTP_201_CREATED)


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            token.blacklist()
        except TokenError:
            raise LocalizedBadRequest(
                tr("Yangilash tokeni noto'g'ri yoki eskirgan.", "Refresh-токен недействителен или истёк.")
            )
        return Response(
            {"detail": tr("Tizimdan muvaffaqiyatli chiqdingiz.", "Вы успешно вышли из системы.")},
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class MeCashbackView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = (
            CashbackTransaction.objects.filter(user=request.user)
            .select_related("order")
            .order_by("-created_at", "-id")
        )
        try:
            page = max(int(request.query_params.get("page", 1) or 1), 1)
        except (ValueError, TypeError):
            page = 1
        try:
            page_size = min(max(int(request.query_params.get("page_size", 20) or 20), 1), 100)
        except (ValueError, TypeError):
            page_size = 20
        total = qs.count()
        start = (page - 1) * page_size
        items = qs[start : start + page_size]
        return Response(
            {
                "count": total,
                "page": page,
                "page_size": page_size,
                "results": CashbackTransactionSerializer(items, many=True).data,
            }
        )


class MeFavoritesListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        fav_ids = Favorite.objects.filter(user=request.user).values_list("product_id", flat=True)
        products = annotate_products_queryset(
            Product.objects.filter(id__in=fav_ids, is_active=True).select_related("category")
        )
        return Response(
            ProductSerializer(products, many=True, context={"request": request, "fav_ids": set(fav_ids)}).data
        )


class MeFavoriteToggleView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id: int):
        product = Product.objects.filter(id=product_id, is_active=True).first()
        if not product:
            return Response(
                {"detail": tr("Mahsulot topilmadi.", "Товар не найден.")},
                status=status.HTTP_404_NOT_FOUND,
            )
        Favorite.objects.get_or_create(user=request.user, product=product)
        return Response({"favorited": True}, status=status.HTTP_200_OK)

    def delete(self, request, product_id: int):
        Favorite.objects.filter(user=request.user, product_id=product_id).delete()
        return Response({"favorited": False}, status=status.HTTP_200_OK)


class MeOrdersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = (
            Order.objects.filter(user=request.user)
            .select_related("pickup_slot")
            .prefetch_related("items__product")
            .order_by("-created_at", "-id")
        )
        return Response(OrderSerializer(orders, many=True, context={"request": request}).data)


class MeTopItemsView(APIView):
    """One-tap "Haftalik savatim": the customer's most-ordered in-stock products.

    Falls back to popular essentials when the customer has no (in-stock) order history.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit = 8
        rows = (
            OrderItem.objects.filter(order__user=request.user)
            .exclude(order__status=Order.Status.CANCELLED)
            .exclude(product__isnull=True)
            .values("product_id")
            .annotate(total_qty=Sum("quantity"), orders_count=Count("order", distinct=True))
            .order_by("-total_qty", "-orders_count")
        )
        ranked_ids = [row["product_id"] for row in rows]
        products_by_id = {
            p.id: p
            for p in annotate_products_queryset(
                Product.objects.filter(id__in=ranked_ids, is_active=True).select_related("category")
            )
        }
        personal = [
            products_by_id[pid]
            for pid in ranked_ids
            if pid in products_by_id and products_by_id[pid].available_stock > 0
        ][:limit]
        is_fallback = not personal

        chosen_ids = {p.id for p in personal}
        if len(personal) < limit:
            popular = annotate_products_queryset(
                Product.objects.filter(is_active=True, is_popular=True)
                .exclude(id__in=chosen_ids)
                .select_related("category")
            )
            for product in popular:
                if len(personal) >= limit:
                    break
                if product.available_stock > 0:
                    personal.append(product)
                    chosen_ids.add(product.id)

        return Response(
            {
                "count": len(personal),
                "is_fallback": is_fallback,
                "results": ProductSerializer(personal, many=True, context={"request": request}).data,
            }
        )
