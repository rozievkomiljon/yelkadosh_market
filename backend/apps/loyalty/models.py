from django.conf import settings
from django.db import models
from django.utils import timezone


class PromoCode(models.Model):
    code = models.CharField(max_length=32, unique=True, db_index=True)
    discount_percent = models.PositiveSmallIntegerField()
    min_subtotal = models.PositiveIntegerField(default=0)
    max_discount = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    valid_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "loyalty_promo_codes"
        ordering = ["code"]

    def save(self, *args, **kwargs):
        self.code = (self.code or "").strip().upper()
        super().save(*args, **kwargs)

    def is_currently_valid(self) -> bool:
        if not self.is_active:
            return False
        if self.valid_until and timezone.now() > self.valid_until:
            return False
        return True

    def __str__(self) -> str:
        return f"{self.code} (-{self.discount_percent}%)"


class CashbackAppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("CashbackTransaction records are append-only and cannot be updated.")

    def delete(self):
        raise PermissionError("CashbackTransaction records are append-only and cannot be deleted.")


class CashbackTransaction(models.Model):
    class TxType(models.TextChoices):
        EARN = "earn", "Earn"
        SPEND = "spend", "Spend"
        REFUND = "refund", "Refund"
        ADJUSTMENT = "adjustment", "Adjustment"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cashback_transactions",
    )
    tx_type = models.CharField(max_length=16, choices=TxType.choices, db_index=True)
    amount = models.IntegerField()
    balance_after = models.IntegerField()
    order = models.ForeignKey(
        "orders.Order",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="cashback_transactions",
    )
    note = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = CashbackAppendOnlyQuerySet.as_manager()

    class Meta:
        db_table = "loyalty_cashback_transactions"
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("CashbackTransaction records are append-only and cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("CashbackTransaction records are append-only and cannot be deleted.")

    def __str__(self) -> str:
        return f"{self.user_id} {self.tx_type} {self.amount:+d} (bal={self.balance_after})"
