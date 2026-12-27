from django.conf import settings
from django.db.models import Count, Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.analytics.services import get_finance_pnl, get_owner_today_summary
from apps.catalog.models import Category, Product
from apps.catalog.serializers import CategorySerializer, ProductSerializer
from apps.catalog.services import annotate_products_queryset, apply_product_filters
from apps.core.exceptions import LocalizedBadRequest, LocalizedForbidden
from apps.core.i18n import tr
from apps.core.permissions import HasInternalServiceKey
from apps.core.utils import normalize_order_code, normalize_phone
from apps.loyalty.models import CashbackTransaction
from apps.loyalty.serializers import CashbackTransactionSerializer
from apps.loyalty.services import get_cashback_balance
from apps.nasiya.services import get_due_and_overdue_accounts
from apps.orders.models import Order, PickupSlot
from apps.orders.serializers import OrderSerializer
from apps.orders.services import create_order, transition_order_status
from apps.pos.models import CashShift


def _require_internal_owner(request):
    raw_tg_id = (request.headers.get("X-Telegram-User-Id") or "").strip()
    if not raw_tg_id or not raw_tg_id.lstrip("-").isdigit():
        raise LocalizedForbidden(
            tr("X-Telegram-User-Id sarlavhasi talab qilinadi.", "Требуется заголовок X-Telegram-User-Id.")
        )
    tg_id = int(raw_tg_id)
    owner_tg_ids = set(getattr(settings, "OWNER_TELEGRAM_IDS", []))
    actor = User.objects.filter(telegram_id=tg_id, role=User.Role.OWNER, is_active=True).first()
    if not actor and tg_id not in owner_tg_ids:
        raise LocalizedForbidden(
            tr("Faqat do'kon egasi uchun ruxsat etilgan.", "Доступ разрешён только владельцу магазина.")
        )
    return tg_id, actor


class InternalBotLinkView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def post(self, request):
        telegram_id = request.data.get("telegram_id")
        if telegram_id is None:
            return Response(
                {"detail": tr("telegram_id talab qilinadi.", "Требуется telegram_id.")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            tg_id = int(telegram_id)
        except (TypeError, ValueError):
            return Response(
                {"detail": tr("telegram_id son bo'lishi kerak.", "telegram_id должен быть числом.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        tg_username = (request.data.get("telegram_username") or "").strip().lstrip("@")
        order_code_raw = (request.data.get("order_code") or "").strip()
        phone_raw = (request.data.get("phone") or "").strip()

        linked = False
        result: dict = {"linked": False}

        user = User.objects.filter(telegram_id=tg_id).first()

        if order_code_raw:
            code = normalize_order_code(order_code_raw)
            order = Order.objects.select_related("pickup_slot", "user").filter(code=code).first()
            if order:
                order.telegram_chat_id = tg_id
                order.telegram_subscribed = True
                order.save(update_fields=["telegram_chat_id", "telegram_subscribed", "updated_at"])
                linked = True
                result.update(
                    {
                        "order_code": order.code,
                        "status": order.status,
                        "status_label_uz": order.status_label_uz,
                        "status_label_ru": order.status_label_ru,
                        "total": order.total,
                        "pickup_slot_label_uz": order.pickup_slot.label_uz,
                        "user_name": order.customer_name,
                    }
                )
                if order.user and order.user.telegram_id is None:
                    order.user.telegram_id = tg_id
                    if tg_username:
                        order.user.telegram_username = tg_username
                    order.user.save(update_fields=["telegram_id", "telegram_username"])
                    user = order.user
                elif order.user:
                    user = order.user

        if phone_raw:
            phone = normalize_phone(phone_raw)
            phone_user = User.objects.filter(phone=phone).first()
            if phone_user:
                existing_holder = User.objects.filter(telegram_id=tg_id).exclude(pk=phone_user.pk).first()
                if existing_holder:
                    existing_holder.telegram_id = None
                    existing_holder.save(update_fields=["telegram_id"])
                phone_user.telegram_id = tg_id
                if tg_username:
                    phone_user.telegram_username = tg_username
                phone_user.save(update_fields=["telegram_id", "telegram_username"])
                user = phone_user
                linked = True
            else:
                recent_order = Order.objects.filter(customer_phone=phone).order_by("-created_at").first()
                if recent_order:
                    Order.objects.filter(customer_phone=phone).update(
                        telegram_chat_id=tg_id,
                        telegram_subscribed=True,
                    )
                    linked = True
                    result.setdefault("order_code", recent_order.code)
                    result.setdefault("user_name", recent_order.customer_name)

        if user:
            linked = True
            result.setdefault("user_name", user.full_name or user.phone)
            result["cashback_balance"] = get_cashback_balance(user)

        result["linked"] = linked
        return Response(result)


class InternalBotCatalogView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        categories = (
            Category.objects.filter(is_active=True)
            .annotate(product_count=Count("products", filter=Q(products__is_active=True)))
            .order_by("sort_order", "id")
        )
        qs = annotate_products_queryset(
            Product.objects.filter(is_active=True).select_related("category")
        )
        deals = (request.query_params.get("deals") or "").strip().lower()
        if deals in ("1", "true", "yes"):
            qs = qs.filter(Q(is_flash_sale=True) | Q(old_price__isnull=False))
        filtered = list(apply_product_filters(qs, request.query_params))
        return Response(
            {
                "categories": CategorySerializer(categories, many=True).data,
                "products": ProductSerializer(filtered, many=True).data,
            }
        )


class InternalBotCashbackView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        raw_tg_id = request.query_params.get("telegram_id")
        if not raw_tg_id or not raw_tg_id.lstrip("-").isdigit():
            return Response({"linked": False, "balance": 0, "transactions": []})
        tg_id = int(raw_tg_id)
        user = User.objects.filter(telegram_id=tg_id).first()
        if not user:
            return Response({"linked": False, "balance": 0, "transactions": []})
        txs = (
            CashbackTransaction.objects.filter(user=user)
            .select_related("order")
            .order_by("-created_at", "-id")[:20]
        )
        return Response(
            {
                "linked": True,
                "full_name": user.full_name or user.phone,
                "balance": get_cashback_balance(user),
                "transactions": CashbackTransactionSerializer(txs, many=True).data,
            }
        )


class InternalBotOrderTransitionView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def post(self, request, code: str):
        raw_tg_id = (request.headers.get("X-Telegram-User-Id") or "").strip()
        if not raw_tg_id or not raw_tg_id.lstrip("-").isdigit():
            raise LocalizedForbidden(
                tr("X-Telegram-User-Id sarlavhasi talab qilinadi.", "Требуется заголовок X-Telegram-User-Id.")
            )
        tg_id = int(raw_tg_id)
        owner_tg_ids = set(getattr(settings, "OWNER_TELEGRAM_IDS", []))
        actor = User.objects.filter(
            telegram_id=tg_id,
            role__in=[User.Role.STAFF, User.Role.OWNER],
            is_active=True,
        ).first()
        if not actor and tg_id not in owner_tg_ids:
            raise LocalizedForbidden(
                tr(
                    "Bu Telegram foydalanuvchisida buyurtmani o'zgartirish huquqi yo'q.",
                    "У этого пользователя Telegram нет прав на изменение заказа.",
                )
            )

        target_status = (request.data.get("target_status") or "").strip()
        reason = (request.data.get("reason") or "").strip()
        actor_name = (request.data.get("actor_name") or "").strip() or (
            actor.full_name if actor else f"TG Owner ({tg_id})"
        )
        order = transition_order_status(
            order_code=code,
            target_status=target_status,
            actor=actor,
            actor_name=actor_name,
            reason=reason,
        )
        return Response(OrderSerializer(order).data)


class InternalBotOwnerTodayView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        return Response(get_owner_today_summary())


class InternalBotOrderDraftView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def post(self, request):
        items = request.data.get("items") or []
        if not isinstance(items, list) or not items:
            raise LocalizedBadRequest(tr("Savat bo'sh.", "Корзина пуста."))

        customer_name = (request.data.get("customer_name") or "").strip() or "Telegram mijoz"
        customer_phone = (request.data.get("customer_phone") or "").strip()
        if not customer_phone:
            raise LocalizedBadRequest(tr("Telefon raqami talab qilinadi.", "Требуется номер телефона."))

        slot_id = request.data.get("pickup_slot_id")
        if not slot_id:
            slot = PickupSlot.objects.filter(is_active=True).order_by("-is_express", "start_time", "id").first()
            if not slot:
                raise LocalizedBadRequest(tr("Faol pickup slot topilmadi.", "Нет активного слота самовывоза."))
            slot_id = slot.id

        raw_tg_id = (request.headers.get("X-Telegram-User-Id") or "").strip()
        linked_user = None
        if raw_tg_id and raw_tg_id.lstrip("-").isdigit():
            linked_user = User.objects.filter(telegram_id=int(raw_tg_id)).first()

        idem_key = (request.headers.get("Idempotency-Key") or request.data.get("idempotency_key") or "").strip() or None
        order, created = create_order(
            items=items,
            pickup_slot_id=int(slot_id),
            customer_name=customer_name,
            customer_phone=customer_phone,
            payment_method=Order.PaymentMethod.PICKUP,
            note=(request.data.get("note") or "Telegram AI bot buyurtma").strip(),
            user=linked_user,
            idempotency_key=idem_key,
        )
        if raw_tg_id and raw_tg_id.lstrip("-").isdigit() and not order.telegram_chat_id:
            order.telegram_chat_id = int(raw_tg_id)
            order.telegram_subscribed = True
            order.save(update_fields=["telegram_chat_id", "telegram_subscribed", "updated_at"])

        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class InternalBotOwnerShiftView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        _require_internal_owner(request)
        from django.utils import timezone

        today = timezone.localdate()
        open_shifts = CashShift.objects.select_related("cashier").filter(status=CashShift.Status.OPEN)
        closed_today = CashShift.objects.select_related("cashier").filter(
            status=CashShift.Status.CLOSED,
            closed_at__date=today,
        )
        return Response(
            {
                "date": today.isoformat(),
                "open_shifts": [
                    {
                        "id": s.id,
                        "cashier_name": s.cashier.full_name or s.cashier.phone,
                        "opening_cash": int(s.opening_cash),
                        "cash_sales_total": int(s.cash_sales_total),
                        "card_sales_total": int(s.card_sales_total),
                        "nasiya_sales_total": int(s.nasiya_sales_total),
                        "expected_cash": s.compute_expected_cash(),
                        "opened_at": s.opened_at.isoformat(),
                    }
                    for s in open_shifts
                ],
                "closed_today": [
                    {
                        "id": s.id,
                        "cashier_name": s.cashier.full_name or s.cashier.phone,
                        "expected_cash": int(s.expected_cash),
                        "actual_cash": int(s.actual_cash or 0),
                        "discrepancy": int(s.discrepancy),
                    }
                    for s in closed_today
                ],
            }
        )


class InternalBotOwnerNasiyaView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        _require_internal_owner(request)
        return Response(get_due_and_overdue_accounts())


class InternalBotOwnerProfitView(APIView):
    authentication_classes = []
    permission_classes = [HasInternalServiceKey]

    def get(self, request):
        _require_internal_owner(request)
        return Response(get_finance_pnl(range_key="today"))
