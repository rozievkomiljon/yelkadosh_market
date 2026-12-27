from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsOwner, IsStaffOrOwner

from .models import CreditAccount
from .serializers import (
    CreditAccountSerializer,
    CreditAdjustSerializer,
    CreditRepaySerializer,
    CreditTransactionSerializer,
)
from .services import adjust_credit_balance, record_repayment


class CreditAccountListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = CreditAccount.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(customer_name__icontains=search) | Q(phone__icontains=search))
        filt = (request.query_params.get("filter") or "").strip().lower()
        today = timezone.localdate()
        reminder_days = int(getattr(settings, "NASIYA_REMINDER_DAYS", 2))
        if filt == "overdue":
            qs = qs.filter(balance__gt=0, next_due_date__lt=today)
        elif filt == "due_soon":
            qs = qs.filter(
                balance__gt=0,
                next_due_date__gte=today,
                next_due_date__lte=today + timedelta(days=reminder_days),
            )
        elif filt == "active_debt":
            qs = qs.filter(balance__gt=0)
        return Response(CreditAccountSerializer(qs, many=True).data)

    def post(self, request):
        serializer = CreditAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = serializer.save()
        return Response(CreditAccountSerializer(account).data, status=status.HTTP_201_CREATED)


class CreditAccountDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT"):
            return [IsOwner()]
        return [IsStaffOrOwner()]

    def get(self, request, pk: int):
        account = CreditAccount.objects.filter(pk=pk).first()
        if not account:
            raise LocalizedNotFound(tr("Nasiya hisobi topilmadi.", "Кредитный счёт не найден."))
        return Response(CreditAccountSerializer(account).data)

    def patch(self, request, pk: int):
        account = CreditAccount.objects.filter(pk=pk).first()
        if not account:
            raise LocalizedNotFound(tr("Nasiya hisobi topilmadi.", "Кредитный счёт не найден."))
        serializer = CreditAccountSerializer(account, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class CreditAccountTransactionsView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request, pk: int):
        account = CreditAccount.objects.filter(pk=pk).first()
        if not account:
            raise LocalizedNotFound(tr("Nasiya hisobi topilmadi.", "Кредитный счёт не найден."))
        txs = account.transactions.select_related("created_by", "override_by", "pos_sale")[:200]
        return Response(CreditTransactionSerializer(txs, many=True).data)


class CreditAccountRepayView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request, pk: int):
        serializer = CreditRepaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        idem_key = (request.headers.get("Idempotency-Key") or "").strip() or None
        account, tx, created = record_repayment(
            account_id=pk,
            amount=data["amount"],
            payment_method=data["payment_method"],
            actor=request.user,
            note=data.get("note", ""),
            shift_id=data.get("shift_id"),
            idempotency_key=idem_key,
        )
        return Response(
            {
                "account": CreditAccountSerializer(account).data,
                "transaction": CreditTransactionSerializer(tx).data,
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class CreditAccountAdjustView(APIView):
    permission_classes = [IsOwner]

    def post(self, request, pk: int):
        serializer = CreditAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account, tx = adjust_credit_balance(
            account_id=pk,
            amount=serializer.validated_data["amount"],
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(
            {
                "account": CreditAccountSerializer(account).data,
                "transaction": CreditTransactionSerializer(tx).data,
            }
        )
