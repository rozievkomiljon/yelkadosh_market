import hmac

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.exceptions import LocalizedForbidden, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsStaffOrOwner
from apps.core.utils import normalize_order_code

from .models import Order, PickupSlot
from .serializers import (
    OrderCreateSerializer,
    OrderSerializer,
    OrderTransitionSerializer,
    PickupSlotSerializer,
)
from .services import create_order, transition_order_status


def _can_view_order(request, order: Order) -> bool:
    token = (request.query_params.get("token") or "").strip()
    if token and hmac.compare_digest(token, order.tracking_token):
        return True
    user = request.user
    if user and user.is_authenticated:
        if user.role in ("staff", "owner"):
            return True
        if order.user_id and order.user_id == user.id:
            return True
    return False


class PickupSlotListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        from datetime import date

        target_date = None
        raw_date = (request.query_params.get("date") or "").strip()
        if raw_date:
            try:
                target_date = date.fromisoformat(raw_date)
            except ValueError:
                target_date = None
        slots = PickupSlot.objects.filter(is_active=True).order_by("-is_express", "start_time", "id")
        return Response(PickupSlotSerializer(slots, many=True, context={"target_date": target_date}).data)


class OrderCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "order_create"

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        idempotency_key = request.headers.get("Idempotency-Key") or request.data.get("idempotency_key")

        order, created = create_order(
            items=data["items"],
            pickup_slot_id=data["pickup_slot_id"],
            pickup_date=data.get("pickup_date"),
            customer_name=data["customer_name"],
            customer_phone=data["customer_phone"],
            payment_method=data["payment_method"],
            promo_code=data.get("promo_code", ""),
            use_cashback=data.get("use_cashback", False),
            note=data.get("note", ""),
            user=request.user if (request.user and request.user.is_authenticated) else None,
            idempotency_key=idempotency_key,
        )
        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrderDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, code: str):
        normalized = normalize_order_code(code)
        order = (
            Order.objects.select_related("pickup_slot")
            .prefetch_related("items__product")
            .filter(code=normalized)
            .first()
        )
        if not order:
            raise LocalizedNotFound(tr("Buyurtma topilmadi.", "Заказ не найден."))
        if not _can_view_order(request, order):
            raise LocalizedForbidden(
                tr(
                    "Bu buyurtmani ko'rish uchun tracking token yoki avtorizatsiya talab qilinadi.",
                    "Для просмотра этого заказа требуется tracking token или авторизация.",
                )
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class OrderReorderView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, code: str):
        normalized = normalize_order_code(code)
        order = (
            Order.objects.prefetch_related("items__product")
            .filter(code=normalized)
            .first()
        )
        if not order:
            raise LocalizedNotFound(tr("Buyurtma topilmadi.", "Заказ не найден."))
        if not _can_view_order(request, order):
            raise LocalizedForbidden(
                tr(
                    "Bu buyurtmani takrorlash uchun ruxsat talab qilinadi.",
                    "Для повторения этого заказа требуется авторизация или tracking token.",
                )
            )

        items_out = []
        warnings = []
        for item in order.items.all():
            product = item.product
            if not product or not product.is_active:
                warnings.append(
                    tr(
                        f"«{item.product_name_uz}» endi sotuvda mavjud emas.",
                        f"«{item.product_name_ru}» больше нет в продаже.",
                    )
                )
                continue
            available = product.available_stock
            can_add = available > 0
            if available == 0:
                warnings.append(
                    tr(
                        f"«{product.name_uz}» hozircha tugagan.",
                        f"«{product.name_ru}» временно закончился.",
                    )
                )
            elif available < item.quantity:
                warnings.append(
                    tr(
                        f"«{product.name_uz}» dan faqat {available} dona mavjud.",
                        f"«{product.name_ru}» доступно только {available} шт.",
                    )
                )
            items_out.append(
                {
                    "product_id": product.id,
                    "slug": product.slug,
                    "name_uz": product.name_uz,
                    "name_ru": product.name_ru,
                    "unit": product.unit,
                    "price": product.price,
                    "image_url": product.image_url,
                    "requested_qty": item.quantity,
                    "available_qty": available,
                    "can_add": can_add,
                }
            )
        return Response({"items": items_out, "warnings": warnings})


class AdminOrderListView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        from datetime import timedelta

        from django.db.models import Q
        from django.utils import timezone

        qs = (
            Order.objects.select_related("pickup_slot")
            .prefetch_related("items__product")
        )
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            qs = qs.filter(status=status_filter)
        slot_filter = (request.query_params.get("pickup_slot") or "").strip()
        if slot_filter:
            if slot_filter.isdigit():
                qs = qs.filter(pickup_slot_id=int(slot_filter))
            else:
                qs = qs.filter(pickup_slot__code=slot_filter)
        date_filter = (request.query_params.get("date") or "").strip().lower()
        today = timezone.localdate()
        if date_filter == "today":
            qs = qs.filter(Q(pickup_date=today) | Q(pickup_date__isnull=True, created_at__date=today))
        elif date_filter == "tomorrow":
            tmr = today + timedelta(days=1)
            qs = qs.filter(pickup_date=tmr)
        pay_filter = (request.query_params.get("payment_method") or "").strip().lower()
        if pay_filter:
            if pay_filter == "cash":
                qs = qs.filter(payment_method__in=[Order.PaymentMethod.CASH, Order.PaymentMethod.PICKUP])
            else:
                qs = qs.filter(payment_method=pay_filter)

        items = list(qs)
        # Sort active orders by earliest upcoming pickup date + slot start time first.
        def _sort_key(o: Order):
            is_done = o.status in (Order.Status.COMPLETED, Order.Status.CANCELLED)
            eff_date = o.pickup_date or (
                timezone.localtime(o.created_at).date()
                if timezone.is_aware(o.created_at)
                else o.created_at.date()
            )
            return (1 if is_done else 0, eff_date, o.pickup_slot.start_time, o.created_at)

        items.sort(key=_sort_key)
        return Response(
            {
                "count": len(items),
                "results": OrderSerializer(items, many=True, context={"request": request}).data,
            }
        )


class AdminOrderTransitionView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request, code: str):
        serializer = OrderTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = transition_order_status(
            order_code=code,
            target_status=serializer.validated_data["target_status"],
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
            settlement_method=serializer.validated_data.get("settlement_method"),
            credit_account_id=serializer.validated_data.get("credit_account_id"),
            owner_pin=serializer.validated_data.get("owner_pin", ""),
        )
        return Response(OrderSerializer(order, context={"request": request}).data)
