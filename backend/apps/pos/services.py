from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import Throttled

from apps.audit.services import log_audit
from apps.catalog.models import Product, StockBatch
from apps.core.exceptions import ConflictError, LocalizedBadRequest, LocalizedForbidden, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.utils import normalize_order_code
from apps.orders.models import OrderSequence

from .models import CashShift, PosPayment, PosSale, PosSaleBatch, PosSaleItem


def next_pos_code() -> str:
    seq, _ = OrderSequence.objects.select_for_update().get_or_create(
        name="pos",
        defaults={"last_number": 1000},
    )
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    return f"#POS-{seq.last_number}"


def _notify_owner_alert(payload: dict) -> None:
    def _send():
        from apps.notifications.dispatcher import dispatch_notification

        dispatch_notification("owner_alert", payload)

    transaction.on_commit(_send)


PIN_MAX_FAILED_ATTEMPTS = 5
PIN_LOCKOUT_SECONDS = 900  # 15 minutes


def _pin_fail_cache_key(actor) -> str:
    actor_id = getattr(actor, "pk", None) or "anon"
    return f"pos_pin_fails:{actor_id}"


def verify_owner_override(*, actor, owner_pin: str = "", reason: str = "", action_label: str = "override"):
    """Verify owner authority directly or via an active owner's hashed POS PIN with brute-force lockout."""
    if actor is not None and getattr(actor, "role", None) == "owner":
        return actor

    fail_key = _pin_fail_cache_key(actor)
    attempts = int(cache.get(fail_key) or 0)
    if attempts >= PIN_MAX_FAILED_ATTEMPTS:
        raise Throttled(
            wait=PIN_LOCKOUT_SECONDS,
            detail=tr(
                "Juda ko'p noto'g'ri PIN kiritildi. 15 daqiqadan so'ng qayta urinib ko'ring.",
                "Слишком много неверных попыток ввода PIN. Повторите через 15 минут.",
            ),
        )

    clean_pin = (owner_pin or "").strip()
    if not clean_pin:
        raise LocalizedForbidden(
            tr(
                f"Bu amal ({action_label}) uchun do'kon egasi PIN kodi talab qilinadi.",
                f"Для этого действия ({action_label}) требуется PIN-код владельца.",
            )
        )

    User = get_user_model()
    owners = User.objects.filter(role=User.Role.OWNER, is_active=True).exclude(pos_pin_hash="")
    for owner in owners:
        if owner.check_pos_pin(clean_pin):
            cache.delete(fail_key)
            return owner

    cache.set(fail_key, attempts + 1, timeout=PIN_LOCKOUT_SECONDS)
    raise LocalizedForbidden(
        tr("Do'kon egasi PIN kodi noto'g'ri.", "Неверный PIN-код владельца.")
    )


def get_open_shift_for_cashier(cashier) -> CashShift | None:
    return (
        CashShift.objects.select_related("cashier", "closed_by")
        .filter(cashier=cashier, status=CashShift.Status.OPEN)
        .first()
    )


def open_cash_shift(*, cashier, opening_cash: int = 0) -> CashShift:
    with transaction.atomic():
        # Lock cashier row to prevent concurrent double-open shifts.
        get_user_model().objects.select_for_update().get(pk=cashier.pk)
        existing = CashShift.objects.filter(cashier=cashier, status=CashShift.Status.OPEN).first()
        if existing:
            raise ConflictError(
                tr("Sizda allaqachon ochiq smena mavjud.", "У вас уже есть открытая смена.")
            )
        shift = CashShift.objects.create(
            cashier=cashier,
            status=CashShift.Status.OPEN,
            opening_cash=max(0, int(opening_cash)),
            expected_cash=max(0, int(opening_cash)),
        )
        log_audit(
            actor=cashier,
            action="shift_opened",
            entity_type="cash_shift",
            entity_id=shift.id,
            old_value=None,
            new_value={"opening_cash": shift.opening_cash, "status": shift.status},
            reason=f"Kassa smenasi #{shift.id} ochildi",
        )
    return shift


def close_cash_shift(*, shift_id: int, actual_cash: int, actor, close_note: str = "") -> CashShift:
    with transaction.atomic():
        shift = (
            CashShift.objects.select_for_update()
            .select_related("cashier")
            .filter(pk=shift_id)
            .first()
        )
        if not shift:
            raise LocalizedNotFound(tr("Smena topilmadi.", "Смена не найдена."))
        if shift.status == CashShift.Status.CLOSED:
            raise ConflictError(tr("Bu smena allaqachon yopilgan.", "Эта смена уже закрыта."))
        if actor.role != "owner" and shift.cashier_id != actor.id:
            raise LocalizedForbidden(
                tr("Faqat o'z smenangizni yoki do'kon egasi yopishi mumkin.", "Закрыть смену может только её кассир или владелец.")
            )

        expected = shift.compute_expected_cash()
        actual = max(0, int(actual_cash))
        discrepancy = actual - expected

        shift.status = CashShift.Status.CLOSED
        shift.expected_cash = expected
        shift.actual_cash = actual
        shift.discrepancy = discrepancy
        shift.closed_at = timezone.now()
        shift.closed_by = actor
        shift.close_note = (close_note or "").strip()
        shift.save(
            update_fields=[
                "status",
                "expected_cash",
                "actual_cash",
                "discrepancy",
                "closed_at",
                "closed_by",
                "close_note",
            ]
        )

        log_audit(
            actor=actor,
            action="shift_closed",
            entity_type="cash_shift",
            entity_id=shift.id,
            old_value={"status": CashShift.Status.OPEN},
            new_value={
                "status": CashShift.Status.CLOSED,
                "opening_cash": shift.opening_cash,
                "cash_sales_total": shift.cash_sales_total,
                "card_sales_total": shift.card_sales_total,
                "nasiya_sales_total": shift.nasiya_sales_total,
                "cash_repayments_total": shift.cash_repayments_total,
                "cash_refunds_total": shift.cash_refunds_total,
                "expected_cash": expected,
                "actual_cash": actual,
                "discrepancy": discrepancy,
            },
            reason=(close_note or "").strip() or f"Kassa smenasi #{shift.id} yopildi",
        )

        if discrepancy != 0:
            _notify_owner_alert(
                {
                    "alert_type": "shift_discrepancy",
                    "title": f"Kassa farqi aniqlandi (Smena #{shift.id})",
                    "actor_name": actor.full_name or actor.phone,
                    "message": (
                        f"Kutilgan: {expected:,} so'm\n"
                        f"Haqiqiy: {actual:,} so'm\n"
                        f"Farq: {discrepancy:+,} so'm"
                    ).replace(",", " "),
                    "reason": shift.close_note or "Smena yopilishi",
                }
            )
    return shift


def create_pos_sale(
    *,
    cashier,
    items: list[dict],
    payments: list[dict],
    discount_percent: Decimal = Decimal("0"),
    owner_pin: str = "",
    override_reason: str = "",
    customer_id: int | None = None,
    credit_account_id: int | None = None,
    idempotency_key: str | None = None,
) -> tuple[PosSale, bool]:
    clean_idem = (idempotency_key or "").strip() or None
    if clean_idem:
        existing = (
            PosSale.objects.filter(idempotency_key=clean_idem)
            .select_related("cashier", "discount_override_by", "refunded_by")
            .prefetch_related("items", "payments")
            .first()
        )
        if existing:
            return existing, False

    if not items:
        raise LocalizedBadRequest(tr("Savat bo'sh.", "Корзина пуста."))
    if not payments:
        raise LocalizedBadRequest(tr("To'lov usuli ko'rsatilmagan.", "Не указан способ оплаты."))

    disc_pct = Decimal(str(discount_percent or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if disc_pct < 0 or disc_pct > 90:
        raise LocalizedBadRequest(tr("Chegirma 0–90% oralig'ida bo'lishi kerak.", "Скидка должна быть 0–90%."))

    cap_pct = Decimal(str(getattr(settings, "POS_STAFF_DISCOUNT_CAP_PERCENT", 10)))
    needs_discount_override = disc_pct > cap_pct and getattr(cashier, "role", None) != "owner"

    requested_qty: dict[int, int] = defaultdict(int)
    for row in items:
        pid = int(row["product_id"])
        qty = int(row["quantity"])
        if qty <= 0:
            raise LocalizedBadRequest(tr("Mahsulot soni 0 dan katta bo'lishi kerak.", "Количество должно быть больше 0."))
        requested_qty[pid] += qty

    sorted_product_ids = sorted(requested_qty.keys())
    today = timezone.localdate()

    try:
        with transaction.atomic():
            if clean_idem:
                existing = (
                    PosSale.objects.select_for_update(of=("self",))
                    .filter(idempotency_key=clean_idem)
                    .select_related("cashier", "discount_override_by", "refunded_by")
                    .prefetch_related("items", "payments")
                    .first()
                )
                if existing:
                    return existing, False

            # Mandatory open shift lock (Lock #1).
            shift = (
                CashShift.objects.select_for_update()
                .filter(cashier=cashier, status=CashShift.Status.OPEN)
                .first()
            )
            if not shift:
                raise ConflictError(
                    tr(
                        "Sotuv qilish uchun avval kassa smenasini oching.",
                        "Сначала откройте кассовую смену для продажи.",
                    )
                )

            override_by = None
            if needs_discount_override:
                override_by = verify_owner_override(
                    actor=cashier,
                    owner_pin=owner_pin,
                    reason=override_reason,
                    action_label=f"chegirma {disc_pct}% > {cap_pct}%",
                )
                if not (override_reason or "").strip():
                    raise LocalizedBadRequest(
                        tr(
                            "Chegirma chegarasidan oshganida sabab kiritish shart.",
                            "При превышении лимита скидки необходимо указать причину.",
                        )
                    )

            # Lock Products sorted by id (Lock #2).
            products = {
                p.id: p
                for p in Product.objects.select_for_update()
                .filter(id__in=sorted_product_ids, is_active=True)
                .order_by("id")
            }
            missing = [pid for pid in sorted_product_ids if pid not in products]
            if missing:
                raise LocalizedNotFound(tr("Ba'zi mahsulotlar topilmadi.", "Некоторые товары не найдены."))

            # Lock non-expired StockBatches FEFO (Lock #3).
            locked_batches = list(
                StockBatch.objects.select_for_update()
                .filter(product_id__in=sorted_product_ids, expiry_date__gte=today, quantity__gt=0)
                .order_by("product_id", "expiry_date", "id")
            )
            batches_by_product: dict[int, list[StockBatch]] = defaultdict(list)
            for b in locked_batches:
                batches_by_product[b.product_id].append(b)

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
                subtotal += int(product.price) * needed

            discount_amount = int((Decimal(subtotal) * disc_pct / Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            discount_amount = min(discount_amount, subtotal)
            final_total = max(subtotal - discount_amount, 0)

            payment_total = 0
            cash_total = 0
            card_total = 0
            nasiya_total = 0
            tendered_total = 0
            change_total = 0
            distinct_methods: set[str] = set()
            normalized_payments = []

            for p_row in payments:
                method = str(p_row["method"]).strip().lower()
                amount = int(p_row["amount"])
                tendered = int(p_row.get("tendered_amount") or 0)
                if amount <= 0:
                    raise LocalizedBadRequest(tr("To'lov summasi 0 dan katta bo'lishi kerak.", "Сумма оплаты должна быть > 0."))
                change = 0
                if method == PosPayment.Method.CASH:
                    if tendered == 0:
                        tendered = amount
                    if tendered < amount:
                        raise LocalizedBadRequest(
                            tr("Berilgan naqd pul yetarli emas.", "Недостаточно внесённых наличных.")
                        )
                    change = tendered - amount
                    cash_total += amount
                elif method == PosPayment.Method.CARD:
                    tendered = amount
                    card_total += amount
                elif method == PosPayment.Method.NASIYA:
                    tendered = amount
                    nasiya_total += amount
                else:
                    raise LocalizedBadRequest(tr("Noto'g'ri to'lov usuli.", "Некорректный способ оплаты."))

                distinct_methods.add(method)
                payment_total += amount
                tendered_total += tendered
                change_total += change
                normalized_payments.append(
                    {"method": method, "amount": amount, "tendered_amount": tendered, "change_amount": change}
                )

            if payment_total != final_total:
                raise LocalizedBadRequest(
                    tr(
                        f"To'lov summasi ({payment_total}) yakuniy summaga ({final_total}) teng emas.",
                        f"Сумма оплаты ({payment_total}) не совпадает с итогом ({final_total}).",
                    )
                )

            if nasiya_total > 0 and not credit_account_id:
                raise LocalizedBadRequest(
                    tr("Nasiya to'lovi uchun mijoz hisobini tanlang.", "Выберите кредитный счёт клиента для насие.")
                )

            if len(distinct_methods) > 1:
                summary_method = PosSale.PaymentMethod.SPLIT
            else:
                summary_method = next(iter(distinct_methods))

            sale_code = next_pos_code()
            sale = PosSale.objects.create(
                code=sale_code,
                shift=shift,
                cashier=cashier,
                customer_id=customer_id,
                credit_account_id=credit_account_id if nasiya_total > 0 else None,
                status=PosSale.Status.COMPLETED,
                payment_method=summary_method,
                subtotal=subtotal,
                discount_percent=disc_pct,
                discount_amount=discount_amount,
                discount_override_by=override_by,
                override_reason=(override_reason or "").strip(),
                total=final_total,
                tendered_total=tendered_total,
                change_amount=change_total,
                idempotency_key=clean_idem,
            )

            for pid in sorted_product_ids:
                product = products[pid]
                qty = requested_qty[pid]
                plan = allocations_plan[pid]
                cost_sum = sum(batch.cost_price * take for batch, take in plan)
                avg_cost = int(round(cost_sum / qty)) if qty > 0 else 0
                sale_item = PosSaleItem.objects.create(
                    sale=sale,
                    product=product,
                    product_name_uz=product.name_uz,
                    product_name_ru=product.name_ru,
                    barcode=product.barcode or "",
                    unit=product.unit,
                    unit_price=product.price,
                    cost_price_snapshot=avg_cost,
                    quantity=qty,
                    line_total=int(product.price) * qty,
                )
                for batch, take in plan:
                    PosSaleBatch.objects.create(
                        sale_item=sale_item,
                        batch=batch,
                        qty_deducted=take,
                        released=False,
                    )

            for p_data in normalized_payments:
                PosPayment.objects.create(sale=sale, **p_data)

            # Hook for Phase 3 Nasiya debt charging when credit_account_id is supplied.
            if nasiya_total > 0 and credit_account_id:
                from apps.nasiya.services import add_credit_debt

                add_credit_debt(
                    account_id=credit_account_id,
                    amount=nasiya_total,
                    actor=cashier,
                    owner_pin=owner_pin,
                    reason=(override_reason or "").strip() or f"POS sotuv {sale.code}",
                    pos_sale=sale,
                    idempotency_key=f"pos-nasiya:{sale.code}",
                )

            shift.cash_sales_total += cash_total
            shift.card_sales_total += card_total
            shift.nasiya_sales_total += nasiya_total
            shift.expected_cash = shift.compute_expected_cash()
            shift.save(
                update_fields=[
                    "cash_sales_total",
                    "card_sales_total",
                    "nasiya_sales_total",
                    "expected_cash",
                ]
            )

            if override_by is not None and needs_discount_override:
                log_audit(
                    actor=cashier,
                    action="pos_discount_override",
                    entity_type="pos_sale",
                    entity_id=sale.code,
                    old_value={"discount_cap_percent": float(cap_pct)},
                    new_value={
                        "discount_percent": float(disc_pct),
                        "discount_amount": discount_amount,
                        "total": final_total,
                        "approved_by": override_by.full_name or override_by.phone,
                    },
                    reason=(override_reason or "").strip(),
                )
                _notify_owner_alert(
                    {
                        "alert_type": "pos_discount_override",
                        "title": f"POS chegirma limiti oshirildi ({sale.code})",
                        "discount_percent": float(disc_pct),
                        "new_price": final_total,
                        "actor_name": cashier.full_name or cashier.phone,
                        "reason": (override_reason or "").strip(),
                    }
                )
    except IntegrityError:
        if clean_idem:
            existing = (
                PosSale.objects.filter(idempotency_key=clean_idem)
                .select_related("cashier", "discount_override_by", "refunded_by")
                .prefetch_related("items", "payments")
                .first()
            )
            if existing:
                return existing, False
        raise

    return (
        PosSale.objects.select_related("cashier", "discount_override_by", "refunded_by")
        .prefetch_related("items", "payments")
        .get(pk=sale.pk),
        True,
    )


def refund_pos_sale(*, sale_code: str, actor, owner_pin: str = "", reason: str = "") -> PosSale:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise LocalizedBadRequest(
            tr("Qaytarish uchun sabab kiritish shart.", "Для возврата необходимо указать причину.")
        )
    normalized_code = normalize_order_code(sale_code)

    with transaction.atomic():
        sale = (
            PosSale.objects.select_for_update(of=("self",))
            .select_related("shift", "cashier")
            .prefetch_related("payments")
            .filter(code=normalized_code)
            .first()
        )
        if not sale:
            raise LocalizedNotFound(tr("POS cheki topilmadi.", "Чек POS не найден."))
        if sale.status == PosSale.Status.REFUNDED:
            raise ConflictError(tr("Bu chek allaqachon qaytarilgan.", "Этот чек уже возвращён."))

        approver = verify_owner_override(
            actor=actor,
            owner_pin=owner_pin,
            reason=clean_reason,
            action_label="POS qaytarish",
        )

        # Lock shift for accurate cash drawer refund update.
        shift = CashShift.objects.select_for_update().get(pk=sale.shift_id)

        # Restore exact FEFO batches.
        allocs = list(
            PosSaleBatch.objects.select_for_update()
            .filter(sale_item__sale=sale, released=False)
            .order_by("batch_id", "id")
        )
        batch_ids = sorted({a.batch_id for a in allocs})
        locked_batches = {
            b.id: b
            for b in StockBatch.objects.select_for_update().filter(id__in=batch_ids).order_by("id")
        }
        for alloc in allocs:
            batch = locked_batches[alloc.batch_id]
            batch.quantity += alloc.qty_deducted
            batch.save(update_fields=["quantity"])
            alloc.released = True
            alloc.save(update_fields=["released"])

        cash_refund = sum(p.amount for p in sale.payments.all() if p.method == PosPayment.Method.CASH)
        nasiya_refund = sum(p.amount for p in sale.payments.all() if p.method == PosPayment.Method.NASIYA)

        if nasiya_refund > 0 and getattr(sale, "credit_account_id", None):
            from apps.nasiya.services import reverse_pos_sale_debt

            reverse_pos_sale_debt(
                account_id=sale.credit_account_id,
                amount=nasiya_refund,
                pos_sale=sale,
                actor=approver,
                reason=clean_reason,
            )

        shift.refunds_total += sale.total
        shift.cash_refunds_total += cash_refund
        shift.expected_cash = shift.compute_expected_cash()
        shift.save(update_fields=["refunds_total", "cash_refunds_total", "expected_cash"])

        sale.status = PosSale.Status.REFUNDED
        sale.refund_reason = clean_reason
        sale.refunded_by = approver
        sale.refunded_at = timezone.now()
        sale.save(update_fields=["status", "refund_reason", "refunded_by", "refunded_at"])

        log_audit(
            actor=actor,
            action="pos_refund",
            entity_type="pos_sale",
            entity_id=sale.code,
            old_value={"status": PosSale.Status.COMPLETED, "total": sale.total},
            new_value={
                "status": PosSale.Status.REFUNDED,
                "cash_refund": cash_refund,
                "approved_by": approver.full_name or approver.phone,
            },
            reason=clean_reason,
        )
        _notify_owner_alert(
            {
                "alert_type": "pos_refund",
                "title": f"POS qaytarish ({sale.code})",
                "order_code": sale.code,
                "new_price": sale.total,
                "actor_name": actor.full_name or actor.phone,
                "reason": clean_reason,
            }
        )

    return (
        PosSale.objects.select_related("cashier", "discount_override_by", "refunded_by")
        .prefetch_related("items", "payments")
        .get(pk=sale.pk)
    )
