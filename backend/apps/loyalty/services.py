from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum

from apps.core.exceptions import ConflictError
from apps.core.i18n import tr

from .models import CashbackTransaction, PromoCode

User = get_user_model()


def get_cashback_balance(user) -> int:
    if not user or not getattr(user, "pk", None):
        return 0
    total = CashbackTransaction.objects.filter(user=user).aggregate(total=Sum("amount"))["total"]
    return int(total or 0)


def record_cashback_transaction(
    *,
    user,
    tx_type: str,
    amount: int,
    order=None,
    note: str = "",
) -> CashbackTransaction:
    with transaction.atomic():
        locked_user = User.objects.select_for_update().get(pk=user.pk)
        current_balance = get_cashback_balance(locked_user)
        new_balance = current_balance + int(amount)
        if new_balance < 0:
            raise ConflictError(
                tr("Keshbek balansi yetarli emas.", "Недостаточно баланса кешбэка.")
            )
        return CashbackTransaction.objects.create(
            user=locked_user,
            tx_type=tx_type,
            amount=int(amount),
            balance_after=new_balance,
            order=order,
            note=note,
        )


def evaluate_promo_code(code: str, subtotal: int) -> dict:
    clean_code = (code or "").strip().upper()
    subtotal_int = max(int(subtotal or 0), 0)
    if not clean_code:
        return {
            "valid": False,
            "code": "",
            "discount_percent": 0,
            "discount_amount": 0,
            "message": tr("Promo-kod kiritilmagan.", "Промокод не указан."),
        }

    promo = PromoCode.objects.filter(code=clean_code).first()
    if not promo or not promo.is_currently_valid():
        return {
            "valid": False,
            "code": clean_code,
            "discount_percent": 0,
            "discount_amount": 0,
            "message": tr("Promo-kod yaroqsiz yoki muddati tugagan.", "Промокод недействителен или истёк."),
        }

    if subtotal_int < promo.min_subtotal:
        return {
            "valid": False,
            "code": promo.code,
            "discount_percent": promo.discount_percent,
            "discount_amount": 0,
            "message": tr(
                f"Minimal buyurtma summasi: {promo.min_subtotal} so'm.",
                f"Минимальная сумма заказа: {promo.min_subtotal} сум.",
            ),
        }

    discount = round(subtotal_int * promo.discount_percent / 100)
    if promo.max_discount is not None:
        discount = min(discount, promo.max_discount)
    discount = min(discount, subtotal_int)
    return {
        "valid": True,
        "code": promo.code,
        "discount_percent": promo.discount_percent,
        "discount_amount": int(discount),
        "message": tr(
            f"{promo.code} qo'llanildi (-{promo.discount_percent}%).",
            f"Промокод {promo.code} применён (-{promo.discount_percent}%).",
        ),
    }
