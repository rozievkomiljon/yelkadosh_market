import math
from collections import defaultdict

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.services import log_audit
from apps.catalog.models import Product, StockBatch
from apps.core.exceptions import ConflictError, LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.utils import normalize_order_code, normalize_phone
from apps.loyalty.models import CashbackTransaction
from apps.loyalty.services import (
    evaluate_promo_code,
    get_cashback_balance,
    record_cashback_transaction,
)

from .models import Order, OrderItem, OrderItemBatch, OrderSequence, PickupSlot

ALLOWED_TRANSITIONS = {
    Order.Status.RECEIVED: {Order.Status.PREPARING, Order.Status.CANCELLED},
    Order.Status.PREPARING: {Order.Status.READY, Order.Status.CANCELLED},
    Order.Status.READY: {Order.Status.COMPLETED, Order.Status.CANCELLED},
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}


def next_order_code() -> str:
    seq, _ = OrderSequence.objects.select_for_update().get_or_create(
        name="order",
        defaults={"last_number": 100},
    )
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    return f"#YM-{seq.last_number}"


def build_order_notification_payload(order: Order) -> dict:
    items = [
        {
            "product_id": item.product_id,
            "name_uz": item.product_name_uz,
            "name_ru": item.product_name_ru,
            "unit": item.unit,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "line_total": item.line_total,
        }
        for item in order.items.all()
    ]
    eff_date = order.pickup_date or (
        timezone.localtime(order.created_at).date()
        if timezone.is_aware(order.created_at)
        else order.created_at.date()
    )
    return {
        "order_id": order.id,
        "order_code": order.code,
        "status": order.status,
        "status_label_uz": order.status_label_uz,
        "status_label_ru": order.status_label_ru,
        "customer_name": order.customer_name,
        "customer_phone": order.customer_phone,
        "pickup_date": eff_date.isoformat(),
        "pickup_start_time": order.pickup_slot.start_time.strftime("%H:%M"),
        "pickup_end_time": order.pickup_slot.end_time.strftime("%H:%M"),
        "pickup_slot_label_uz": order.pickup_slot.label_uz,
        "pickup_slot_label_ru": order.pickup_slot.label_ru,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "note": order.note,
        "subtotal": order.subtotal,
        "promo_code": order.promo_code,
        "promo_discount": order.promo_discount,
        "cashback_used": order.cashback_used,
        "cashback_earned": order.cashback_earned,
        "total": order.total,
        "cancel_reason": order.cancel_reason,
        "telegram_chat_id": order.telegram_chat_id,
        "telegram_subscribed": order.telegram_subscribed,
        "items": items,
    }


def _schedule_notification(event: str, payload: dict) -> None:
    def _send():
        from apps.notifications.dispatcher import dispatch_notification

        dispatch_notification(event, payload)

    transaction.on_commit(_send)


def get_pickup_slot_current_orders(slot: PickupSlot, target_date=None) -> int:
    from django.db.models import Q

    day = target_date or timezone.localdate()
    return (
        Order.objects.filter(pickup_slot=slot)
        .filter(Q(pickup_date=day) | Q(pickup_date__isnull=True, created_at__date=day))
        .exclude(status__in=[Order.Status.CANCELLED, Order.Status.COMPLETED])
        .count()
    )


def create_order(
    *,
    items: list[dict],
    pickup_slot_id: int,
    customer_name: str,
    customer_phone: str,
    payment_method: str = Order.PaymentMethod.CASH,
    pickup_date=None,
    promo_code: str = "",
    use_cashback: bool = False,
    note: str = "",
    user=None,
    idempotency_key: str | None = None,
) -> tuple[Order, bool]:
    clean_idem = (idempotency_key or "").strip() or None
    if clean_idem:
        existing = (
            Order.objects.filter(idempotency_key=clean_idem)
            .select_related("pickup_slot")
            .prefetch_related("items__product")
            .first()
        )
        if existing:
            return existing, False

    if not items:
        raise LocalizedBadRequest(
            tr("Savat bo'sh. Kamida bitta mahsulot tanlang.", "Корзина пуста. Выберите хотя бы один товар.")
        )

    # Consolidate quantities by product_id
    requested_qty: dict[int, int] = defaultdict(int)
    for row in items:
        pid = int(row["product_id"])
        qty = int(row["quantity"])
        if qty <= 0:
            raise LocalizedBadRequest(
                tr("Mahsulot soni 0 dan katta bo'lishi kerak.", "Количество товара должно быть больше 0.")
            )
        requested_qty[pid] += qty

    sorted_product_ids = sorted(requested_qty.keys())
    today = timezone.localdate()
    eff_pickup_date = pickup_date or today
    if eff_pickup_date < today:
        raise LocalizedBadRequest(
            tr("Olib ketish sanasi o'tgan kun bo'lishi mumkin emas.", "Дата самовывоза не может быть в прошлом.")
        )

    if payment_method == Order.PaymentMethod.ONLINE and not getattr(settings, "ONLINE_PAYMENTS_ENABLED", False):
        raise LocalizedBadRequest(
            tr(
                "Onlayn to'lovlar hozircha o'chirilgan. Olib ketishda naqd yoki karta to'lovini tanlang.",
                "Онлайн-оплата временно отключена. Выберите оплату при самовывозе.",
            )
        )

    try:
        with transaction.atomic():
            if clean_idem:
                existing = (
                    Order.objects.select_for_update(of=("self",))
                    .filter(idempotency_key=clean_idem)
                    .select_related("pickup_slot")
                    .prefetch_related("items__product")
                    .first()
                )
                if existing:
                    return existing, False

            slot = PickupSlot.objects.select_for_update().filter(pk=pickup_slot_id, is_active=True).first()
            if not slot:
                raise LocalizedNotFound(
                    tr("Tanlangan olib ketish vaqti topilmadi.", "Выбранный слот самовывоза не найден.")
                )
            if get_pickup_slot_current_orders(slot, target_date=eff_pickup_date) >= slot.max_orders:
                raise ConflictError(
                    tr(
                        "Bu vaqt oralig'ida joy qolmagan. Boshqa vaqtni tanlang.",
                        "На это время слоты заполнены. Выберите другое время.",
                    )
                )

            # Deterministic locking order prevents deadlocks under concurrent checkouts.
            products = {
                p.id: p
                for p in Product.objects.select_for_update()
                .filter(id__in=sorted_product_ids, is_active=True)
                .order_by("id")
            }
            missing = [pid for pid in sorted_product_ids if pid not in products]
            if missing:
                raise LocalizedNotFound(
                    tr("Ba'zi mahsulotlar topilmadi yoki sotuvda emas.", "Некоторые товары не найдены или недоступны.")
                )

            locked_batches = list(
                StockBatch.objects.select_for_update()
                .filter(product_id__in=sorted_product_ids, expiry_date__gte=today, quantity__gt=0)
                .order_by("product_id", "expiry_date", "id")
            )
            batches_by_product: dict[int, list[StockBatch]] = defaultdict(list)
            for batch in locked_batches:
                batches_by_product[batch.product_id].append(batch)

            allocations_plan: dict[int, list[tuple[StockBatch, int]]] = {}
            subtotal = 0
            for pid in sorted_product_ids:
                product = products[pid]
                needed = requested_qty[pid]
                product_batches = batches_by_product.get(pid, [])
                available = sum(b.quantity for b in product_batches)
                if available < needed:
                    raise ConflictError(
                        tr(
                            f"«{product.name_uz}» uchun zaxira yetarli emas (mavjud: {available}, so'ralgan: {needed}).",
                            f"Недостаточно остатка для «{product.name_ru}» (доступно: {available}, запрошено: {needed}).",
                        )
                    )

                plan: list[tuple[StockBatch, int]] = []
                remaining = needed
                for batch in product_batches:
                    if remaining <= 0:
                        break
                    take = min(batch.quantity, remaining)
                    if take > 0:
                        batch.quantity -= take
                        batch.save(update_fields=["quantity"])
                        plan.append((batch, take))
                        remaining -= take
                allocations_plan[pid] = plan
                subtotal += product.price * needed

            promo_applied = ""
            promo_discount = 0
            if promo_code and promo_code.strip():
                promo_result = evaluate_promo_code(promo_code, subtotal)
                if not promo_result["valid"]:
                    raise LocalizedBadRequest(promo_result["message"])
                promo_applied = promo_result["code"]
                promo_discount = int(promo_result["discount_amount"])

            payable_before_cashback = max(subtotal - promo_discount, 0)
            cashback_to_spend = 0
            authed_user = user if (user is not None and getattr(user, "is_authenticated", False)) else None
            if use_cashback and authed_user is not None and payable_before_cashback > 0:
                # Lock the user row before reading the cashback balance to prevent double-spend races.
                authed_user = get_user_model().objects.select_for_update().get(pk=authed_user.pk)
                balance = get_cashback_balance(authed_user)
                cashback_to_spend = min(max(balance, 0), payable_before_cashback)

            final_total = max(payable_before_cashback - cashback_to_spend, 0)
            order_code = next_order_code()

            payment_status = Order.PaymentStatus.PENDING
            if final_total == 0:
                payment_status = Order.PaymentStatus.PAID

            order = Order.objects.create(
                code=order_code,
                user=authed_user,
                customer_name=customer_name.strip(),
                customer_phone=normalize_phone(customer_phone),
                pickup_slot=slot,
                pickup_date=eff_pickup_date,
                status=Order.Status.RECEIVED,
                payment_method=payment_method,
                payment_status=payment_status,
                note=(note or "").strip(),
                promo_code=promo_applied,
                subtotal=subtotal,
                promo_discount=promo_discount,
                cashback_used=cashback_to_spend,
                cashback_earned=0,
                total=final_total,
                idempotency_key=clean_idem,
                telegram_chat_id=authed_user.telegram_id if (authed_user and authed_user.telegram_id) else None,
                telegram_subscribed=bool(authed_user and authed_user.telegram_id),
            )

            for pid in sorted_product_ids:
                product = products[pid]
                qty = requested_qty[pid]
                order_item = OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name_uz=product.name_uz,
                    product_name_ru=product.name_ru,
                    unit=product.unit,
                    image_url=product.image_url,
                    unit_price=product.price,
                    quantity=qty,
                    line_total=product.price * qty,
                )
                for batch, take in allocations_plan[pid]:
                    OrderItemBatch.objects.create(
                        order_item=order_item,
                        batch=batch,
                        qty_reserved=take,
                        released=False,
                    )

            if cashback_to_spend > 0 and authed_user is not None:
                record_cashback_transaction(
                    user=authed_user,
                    tx_type=CashbackTransaction.TxType.SPEND,
                    amount=-cashback_to_spend,
                    order=order,
                    note=f"Buyurtma {order.code} uchun ishlatildi",
                )

            payload = build_order_notification_payload(order)
            _schedule_notification("order_created", payload)
    except IntegrityError:
        if clean_idem:
            existing = (
                Order.objects.filter(idempotency_key=clean_idem)
                .select_related("pickup_slot")
                .prefetch_related("items__product")
                .first()
            )
            if existing:
                return existing, False
        raise

    order = (
        Order.objects.select_related("pickup_slot")
        .prefetch_related("items__product")
        .get(pk=order.pk)
    )
    # Defensive ledger idempotency on refund/earn happens inside transition_order_status below.
    return order, True


def transition_order_status(
    *,
    order_code: str,
    target_status: str,
    actor=None,
    actor_name: str = "",
    reason: str = "",
    settlement_method: str | None = None,
    credit_account_id: int | None = None,
    owner_pin: str = "",
) -> Order:
    normalized_code = normalize_order_code(order_code)
    clean_reason = (reason or "").strip()

    with transaction.atomic():
        order = (
            Order.objects.select_for_update(of=("self",))
            .select_related("pickup_slot", "user")
            .filter(code=normalized_code)
            .first()
        )
        if not order:
            raise LocalizedNotFound(
                tr("Buyurtma topilmadi.", "Заказ не найден.")
            )

        if target_status not in Order.Status.values:
            raise LocalizedBadRequest(
                tr("Noto'g'ri buyurtma holati.", "Некорректный статус заказа.")
            )

        allowed = ALLOWED_TRANSITIONS.get(order.status, set())
        if target_status not in allowed:
            raise ConflictError(
                tr(
                    f"«{order.status_label_uz}» holatidan «{Order.STATUS_LABELS_UZ.get(target_status, target_status)}» holatiga o'tib bo'lmaydi.",
                    f"Невозможен переход из статуса «{order.status_label_ru}» в «{Order.STATUS_LABELS_RU.get(target_status, target_status)}».",
                )
            )

        if target_status == Order.Status.CANCELLED and not clean_reason:
            raise LocalizedBadRequest(
                tr(
                    "Buyurtmani bekor qilish uchun sabab kiritish shart.",
                    "Для отмены заказа необходимо указать причину.",
                )
            )

        old_status = order.status
        order.status = target_status
        update_fields = ["status", "updated_at"]

        if target_status == Order.Status.CANCELLED:
            order.cancel_reason = clean_reason
            update_fields.append("cancel_reason")

            if not order.stock_released:
                allocs = list(
                    OrderItemBatch.objects.select_for_update()
                    .filter(order_item__order=order, released=False)
                    .order_by("batch_id", "id")
                )
                batch_ids = sorted({a.batch_id for a in allocs})
                locked_batches = {
                    b.id: b
                    for b in StockBatch.objects.select_for_update()
                    .filter(id__in=batch_ids)
                    .order_by("id")
                }
                for alloc in allocs:
                    batch = locked_batches[alloc.batch_id]
                    batch.quantity += alloc.qty_reserved
                    batch.save(update_fields=["quantity"])
                    alloc.released = True
                    alloc.save(update_fields=["released"])
                order.stock_released = True
                update_fields.append("stock_released")

            if order.cashback_used > 0 and order.user_id:
                already_refunded = CashbackTransaction.objects.filter(
                    order=order, tx_type=CashbackTransaction.TxType.REFUND
                ).exists()
                if not already_refunded:
                    record_cashback_transaction(
                        user=order.user,
                        tx_type=CashbackTransaction.TxType.REFUND,
                        amount=order.cashback_used,
                        order=order,
                        note=f"Buyurtma {order.code} bekor qilingani uchun qaytarildi",
                    )

            if order.payment_status == Order.PaymentStatus.PAID:
                order.payment_status = Order.PaymentStatus.REFUNDED
                update_fields.append("payment_status")

        elif target_status == Order.Status.COMPLETED:
            clean_settlement = (settlement_method or "").strip().lower()
            if clean_settlement == "nasiya":
                if not credit_account_id:
                    raise LocalizedBadRequest(
                        tr("Nasiya uchun mijoz hisobini tanlang.", "Для насие выберите кредитный счёт клиента.")
                    )
                if order.total > 0 and order.payment_status != Order.PaymentStatus.PAID:
                    from apps.nasiya.services import add_credit_debt

                    add_credit_debt(
                        account_id=int(credit_account_id),
                        amount=int(order.total),
                        actor=actor,
                        owner_pin=owner_pin,
                        reason=clean_reason or f"Click & Collect {order.code} nasiyaga berildi",
                        order=order,
                        idempotency_key=f"order-nasiya:{order.code}",
                    )
                order.payment_method = Order.PaymentMethod.NASIYA
                order.credit_account_id = int(credit_account_id)
                update_fields.extend(["payment_method", "credit_account"])
                log_audit(
                    actor=actor,
                    actor_name=actor_name,
                    action="order_settled_nasiya",
                    entity_type="order",
                    entity_id=order.code,
                    old_value={"status": old_status, "payment_status": order.payment_status},
                    new_value={
                        "status": target_status,
                        "payment_method": "nasiya",
                        "credit_account_id": int(credit_account_id),
                        "amount": int(order.total),
                    },
                    reason=clean_reason or f"Buyurtma {order.code} nasiyaga (qarzga) topshirildi",
                )
            elif clean_settlement in ("cash", "card"):
                order.payment_method = clean_settlement
                order.payment_status = Order.PaymentStatus.PAID
                update_fields.extend(["payment_method", "payment_status"])
            else:
                order.payment_status = Order.PaymentStatus.PAID
                update_fields.append("payment_status")
            if order.user_id and order.cashback_earned == 0 and order.total > 0:
                already_earned = CashbackTransaction.objects.filter(
                    order=order, tx_type=CashbackTransaction.TxType.EARN
                ).exists()
                if not already_earned:
                    rate = float(getattr(settings, "CASHBACK_EARN_RATE", 0.03))
                    earned = int(math.floor(order.total * rate))
                    if earned > 0:
                        record_cashback_transaction(
                            user=order.user,
                            tx_type=CashbackTransaction.TxType.EARN,
                            amount=earned,
                            order=order,
                            note=f"Buyurtma {order.code} uchun 3% keshbek",
                        )
                        order.cashback_earned = earned
                        update_fields.append("cashback_earned")

        order.save(update_fields=update_fields)

        if target_status == Order.Status.CANCELLED:
            log_audit(
                actor=actor,
                actor_name=actor_name,
                action="order_cancelled",
                entity_type="order",
                entity_id=order.code,
                old_value={"status": old_status},
                new_value={"status": target_status, "stock_released": order.stock_released},
                reason=clean_reason,
            )
        elif clean_reason:
            log_audit(
                actor=actor,
                actor_name=actor_name,
                action="order_status_changed",
                entity_type="order",
                entity_id=order.code,
                old_value={"status": old_status},
                new_value={"status": target_status},
                reason=clean_reason,
            )

        payload = build_order_notification_payload(order)
        payload["old_status"] = old_status
        payload["new_status"] = target_status
        payload["actor_name"] = actor_name or (getattr(actor, "full_name", "") if actor else "")
        _schedule_notification("order_status_changed", payload)

    return (
        Order.objects.select_related("pickup_slot")
        .prefetch_related("items__product")
        .get(pk=order.pk)
    )
