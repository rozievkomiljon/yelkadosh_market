from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import log_audit
from apps.core.exceptions import ConflictError, LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.pos.models import CashShift
from apps.pos.services import verify_owner_override

from .models import CreditAccount, CreditTransaction


def _notify_owner_alert(payload: dict) -> None:
    def _send():
        from apps.notifications.dispatcher import dispatch_notification

        dispatch_notification("owner_alert", payload)

    transaction.on_commit(_send)


def add_credit_debt(
    *,
    account_id: int,
    amount: int,
    actor,
    owner_pin: str = "",
    reason: str = "",
    pos_sale=None,
    order=None,
    idempotency_key: str | None = None,
) -> CreditTransaction:
    clean_idem = (idempotency_key or "").strip() or None
    if amount <= 0:
        raise LocalizedBadRequest(tr("Qarz summasi 0 dan katta bo'lishi kerak.", "Сумма долга должна быть > 0."))

    with transaction.atomic():
        if clean_idem:
            existing = CreditTransaction.objects.filter(idempotency_key=clean_idem).first()
            if existing:
                return existing

        account = CreditAccount.objects.select_for_update().filter(pk=account_id, is_active=True).first()
        if not account:
            raise LocalizedNotFound(tr("Nasiya mijoz hisobi topilmadi.", "Кредитный счёт клиента не найден."))

        new_balance = int(account.balance) + int(amount)
        override_by = None
        if new_balance > int(account.credit_limit):
            if getattr(actor, "role", None) != "owner" and not (owner_pin or "").strip():
                raise ConflictError(
                    tr(
                        f"Kredit limiti oshmoqda ({new_balance:,} > {account.credit_limit:,} so'm). Do'kon egasi tasdig'i kerak.".replace(",", " "),
                        f"Превышение кредитного лимита ({new_balance:,} > {account.credit_limit:,} сум). Требуется подтверждение владельца.".replace(",", " "),
                    )
                )
            override_by = verify_owner_override(
                actor=actor,
                owner_pin=owner_pin,
                reason=reason,
                action_label="nasiya kredit limiti oshirish",
            )
            log_audit(
                actor=actor,
                action="nasiya_limit_override",
                entity_type="credit_account",
                entity_id=account.id,
                old_value={"balance": account.balance, "credit_limit": account.credit_limit},
                new_value={
                    "new_balance": new_balance,
                    "added_amount": amount,
                    "approved_by": override_by.full_name or override_by.phone,
                },
                reason=(reason or "").strip() or "Nasiya limiti oshirildi",
            )
            _notify_owner_alert(
                {
                    "alert_type": "nasiya_limit_override",
                    "title": f"Nasiya limiti oshirildi: {account.customer_name}",
                    "new_price": new_balance,
                    "actor_name": actor.full_name or actor.phone,
                    "reason": (reason or "").strip() or "POS nasiya",
                }
            )

        was_zero = account.balance == 0
        account.balance = new_balance
        update_fields = ["balance", "updated_at"]
        if was_zero or not account.next_due_date:
            account.next_due_date = timezone.localdate() + timedelta(days=int(account.due_days or 14))
            update_fields.append("next_due_date")
        account.save(update_fields=update_fields)

        tx = CreditTransaction.objects.create(
            account=account,
            tx_type=CreditTransaction.TxType.DEBT_ADD,
            amount=int(amount),
            balance_after=new_balance,
            order=order,
            pos_sale=pos_sale,
            note=(reason or "").strip(),
            created_by=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
            override_by=override_by,
            idempotency_key=clean_idem,
        )
    return tx


def record_repayment(
    *,
    account_id: int,
    amount: int,
    payment_method: str = "cash",
    actor=None,
    note: str = "",
    shift_id: int | None = None,
    idempotency_key: str | None = None,
) -> tuple[CreditAccount, CreditTransaction, bool]:
    clean_idem = (idempotency_key or "").strip() or None
    if amount <= 0:
        raise LocalizedBadRequest(tr("To'lov summasi 0 dan katta bo'lishi kerak.", "Сумма оплаты должна быть > 0."))

    if clean_idem:
        existing = CreditTransaction.objects.select_related("account").filter(idempotency_key=clean_idem).first()
        if existing:
            return existing.account, existing, False

    try:
        with transaction.atomic():
            if clean_idem:
                existing = CreditTransaction.objects.select_related("account").filter(idempotency_key=clean_idem).first()
                if existing:
                    return existing.account, existing, False

            account = CreditAccount.objects.select_for_update().filter(pk=account_id).first()
            if not account:
                raise LocalizedNotFound(tr("Nasiya mijoz hisobi topilmadi.", "Кредитный счёт клиента не найден."))
            if amount > int(account.balance):
                raise ConflictError(
                    tr(
                        f"To'lov summasi joriy qarzdan ({account.balance:,} so'm) ko'p bo'lishi mumkin emas.".replace(",", " "),
                        f"Сумма оплаты превышает текущий долг ({account.balance:,} сум).".replace(",", " "),
                    )
                )

            shift = None
            if payment_method == "cash":
                if shift_id:
                    shift = CashShift.objects.select_for_update().filter(
                        pk=shift_id, status=CashShift.Status.OPEN
                    ).first()
                elif actor and getattr(actor, "is_authenticated", False):
                    shift = CashShift.objects.select_for_update().filter(
                        cashier=actor, status=CashShift.Status.OPEN
                    ).first()

            new_balance = max(0, int(account.balance) - int(amount))
            account.balance = new_balance
            update_fields = ["balance", "updated_at"]
            if new_balance == 0:
                account.next_due_date = None
                update_fields.append("next_due_date")
            account.save(update_fields=update_fields)

            tx = CreditTransaction.objects.create(
                account=account,
                tx_type=CreditTransaction.TxType.REPAYMENT,
                amount=-int(amount),
                balance_after=new_balance,
                payment_method=payment_method,
                shift=shift,
                note=(note or "").strip() or "Nasiya to'lovi",
                created_by=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
                idempotency_key=clean_idem,
            )

            if shift is not None and payment_method == "cash":
                shift.cash_repayments_total += int(amount)
                shift.expected_cash = shift.compute_expected_cash()
                shift.save(update_fields=["cash_repayments_total", "expected_cash"])

            log_audit(
                actor=actor,
                action="nasiya_repayment",
                entity_type="credit_account",
                entity_id=account.id,
                old_value={"balance": new_balance + int(amount)},
                new_value={"balance": new_balance, "paid": int(amount), "method": payment_method},
                reason=(note or "").strip() or "Nasiya to'lovi qabul qilindi",
            )
    except IntegrityError:
        if clean_idem:
            existing = CreditTransaction.objects.select_related("account").filter(idempotency_key=clean_idem).first()
            if existing:
                return existing.account, existing, False
        raise

    return account, tx, True


def reverse_pos_sale_debt(*, account_id: int, amount: int, pos_sale, actor, reason: str) -> CreditTransaction:
    with transaction.atomic():
        account = CreditAccount.objects.select_for_update().get(pk=account_id)
        reduce_by = min(int(account.balance), max(0, int(amount)))
        new_balance = int(account.balance) - reduce_by
        account.balance = new_balance
        update_fields = ["balance", "updated_at"]
        if new_balance == 0:
            account.next_due_date = None
            update_fields.append("next_due_date")
        account.save(update_fields=update_fields)
        return CreditTransaction.objects.create(
            account=account,
            tx_type=CreditTransaction.TxType.ADJUSTMENT,
            amount=-reduce_by,
            balance_after=new_balance,
            pos_sale=pos_sale,
            note=f"POS qaytarish {pos_sale.code}: {reason}",
            created_by=actor,
        )


def adjust_credit_balance(*, account_id: int, amount: int, actor, reason: str) -> tuple[CreditAccount, CreditTransaction]:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise LocalizedBadRequest(tr("Sabab kiritish shart.", "Необходимо указать причину."))
    if amount == 0:
        raise LocalizedBadRequest(tr("Summa 0 bo'lmasligi kerak.", "Сумма не должна быть равна 0."))

    with transaction.atomic():
        account = CreditAccount.objects.select_for_update().filter(pk=account_id).first()
        if not account:
            raise LocalizedNotFound(tr("Nasiya mijoz hisobi topilmadi.", "Кредитный счёт клиента не найден."))
        new_balance = int(account.balance) + int(amount)
        if new_balance < 0:
            raise ConflictError(tr("Balans manfiy bo'lishi mumkin emas.", "Баланс не может быть отрицательным."))
        old_balance = int(account.balance)
        account.balance = new_balance
        update_fields = ["balance", "updated_at"]
        if new_balance == 0:
            account.next_due_date = None
            update_fields.append("next_due_date")
        elif old_balance == 0:
            account.next_due_date = timezone.localdate() + timedelta(days=int(account.due_days or 14))
            update_fields.append("next_due_date")
        account.save(update_fields=update_fields)

        tx = CreditTransaction.objects.create(
            account=account,
            tx_type=CreditTransaction.TxType.ADJUSTMENT,
            amount=int(amount),
            balance_after=new_balance,
            note=clean_reason,
            created_by=actor,
        )
        log_audit(
            actor=actor,
            action="nasiya_adjustment",
            entity_type="credit_account",
            entity_id=account.id,
            old_value={"balance": old_balance},
            new_value={"balance": new_balance, "delta": int(amount)},
            reason=clean_reason,
        )
    return account, tx


def get_due_and_overdue_accounts(days_ahead: int | None = None) -> dict:
    today = timezone.localdate()
    reminder_days = (
        int(days_ahead)
        if days_ahead is not None
        else int(getattr(settings, "NASIYA_REMINDER_DAYS", 2))
    )
    limit_date = today + timedelta(days=reminder_days)
    qs = CreditAccount.objects.filter(
        is_active=True,
        balance__gt=0,
        next_due_date__isnull=False,
        next_due_date__lte=limit_date,
    ).order_by("next_due_date", "-balance")

    overdue = []
    due_soon = []
    for acc in qs:
        delta = (acc.next_due_date - today).days
        row = {
            "account_id": acc.id,
            "customer_name": acc.customer_name,
            "phone": acc.phone,
            "telegram_chat_id": acc.telegram_chat_id,
            "balance": int(acc.balance),
            "credit_limit": int(acc.credit_limit),
            "next_due_date": acc.next_due_date.isoformat(),
            "days_delta": delta,
            "status": "overdue" if delta < 0 else "due_soon",
        }
        if delta < 0:
            overdue.append(row)
        else:
            due_soon.append(row)

    total_active_debt = sum(
        CreditAccount.objects.filter(is_active=True, balance__gt=0).values_list("balance", flat=True)
    )
    return {
        "date": today.isoformat(),
        "total_active_debt": int(total_active_debt),
        "overdue_count": len(overdue),
        "due_soon_count": len(due_soon),
        "overdue": overdue,
        "due_soon": due_soon,
        "all_flagged": overdue + due_soon,
    }
