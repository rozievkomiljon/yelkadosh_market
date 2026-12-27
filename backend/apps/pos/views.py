from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_audit
from apps.core.exceptions import LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsOwner, IsStaffOrOwner
from apps.core.utils import normalize_order_code

from .models import CashShift, PosSale
from .serializers import (
    CashShiftSerializer,
    OwnerPinSetSerializer,
    PosSaleCreateSerializer,
    PosSaleRefundSerializer,
    PosSaleSerializer,
    ShiftCloseSerializer,
    ShiftOpenSerializer,
)
from .services import (
    close_cash_shift,
    create_pos_sale,
    get_open_shift_for_cashier,
    open_cash_shift,
    refund_pos_sale,
)


class OwnerPosPinView(APIView):
    permission_classes = [IsOwner]

    def post(self, request):
        serializer = OwnerPinSetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.set_pos_pin(serializer.validated_data["pin"])
        request.user.save(update_fields=["pos_pin_hash"])
        log_audit(
            actor=request.user,
            action="owner_pos_pin_updated",
            entity_type="user",
            entity_id=request.user.id,
            old_value=None,
            new_value={"has_pos_pin": True},
            reason="Do'kon egasi POS tasdiqlash PIN kodi yangilandi",
        )
        return Response({"ok": True, "detail": tr("PIN kod saqlandi.", "PIN-код сохранён.")})


class CurrentShiftView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        shift = get_open_shift_for_cashier(request.user)
        if not shift:
            return Response({"shift": None})
        return Response({"shift": CashShiftSerializer(shift).data})


class ShiftListView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = (
            CashShift.objects.select_related("cashier", "closed_by")
            .annotate(_sales_count=Count("sales"))
        )
        if request.user.role != "owner":
            qs = qs.filter(cashier=request.user)
        return Response(CashShiftSerializer(qs[:100], many=True).data)


class ShiftOpenView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request):
        serializer = ShiftOpenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shift = open_cash_shift(
            cashier=request.user,
            opening_cash=serializer.validated_data["opening_cash"],
        )
        return Response(CashShiftSerializer(shift).data, status=status.HTTP_201_CREATED)


class ShiftCloseView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request, pk: int):
        serializer = ShiftCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shift = close_cash_shift(
            shift_id=pk,
            actual_cash=serializer.validated_data["actual_cash"],
            actor=request.user,
            close_note=serializer.validated_data.get("close_note", ""),
        )
        return Response(CashShiftSerializer(shift).data)


class PosSaleListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = PosSale.objects.select_related("cashier", "discount_override_by", "refunded_by").prefetch_related(
            "items", "payments"
        )
        shift_id = (request.query_params.get("shift_id") or "").strip()
        if shift_id.isdigit():
            qs = qs.filter(shift_id=int(shift_id))
        elif request.user.role != "owner":
            qs = qs.filter(cashier=request.user)
        return Response(PosSaleSerializer(qs[:100], many=True).data)

    def post(self, request):
        serializer = PosSaleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        idem_key = (request.headers.get("Idempotency-Key") or "").strip() or None
        sale, created = create_pos_sale(
            cashier=request.user,
            items=data["items"],
            payments=data["payments"],
            discount_percent=data.get("discount_percent", 0),
            owner_pin=data.get("owner_pin", ""),
            override_reason=data.get("override_reason", ""),
            customer_id=data.get("customer_id"),
            credit_account_id=data.get("credit_account_id"),
            idempotency_key=idem_key,
        )
        return Response(
            PosSaleSerializer(sale).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class PosSaleDetailView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request, code: str):
        norm = normalize_order_code(code)
        sale = (
            PosSale.objects.select_related("cashier", "discount_override_by", "refunded_by")
            .prefetch_related("items", "payments")
            .filter(code=norm)
            .first()
        )
        if not sale:
            raise LocalizedNotFound(tr("POS cheki topilmadi.", "Чек POS не найден."))
        return Response(PosSaleSerializer(sale).data)


class PosSaleRefundView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request, code: str):
        serializer = PosSaleRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sale = refund_pos_sale(
            sale_code=code,
            actor=request.user,
            owner_pin=serializer.validated_data.get("owner_pin", ""),
            reason=serializer.validated_data["reason"],
        )
        return Response(PosSaleSerializer(sale).data)
