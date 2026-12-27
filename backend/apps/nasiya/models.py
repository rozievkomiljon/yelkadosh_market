from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.utils import normalize_phone


class CreditAppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("CreditTransaction records are append-only and cannot be updated.")

    def delete(self):
        raise PermissionError("CreditTransaction records are append-only and cannot be deleted.")


class CreditAccount(models.Model):
    customer_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=24, unique=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="credit_accounts",
    )
    telegram_chat_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    credit_limit = models.PositiveBigIntegerField(default=500000)
    balance = models.PositiveBigIntegerField(default=0)
    due_days = models.PositiveSmallIntegerField(default=14)
    next_due_date = models.DateField(null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "nasiya_credit_accounts"
        ordering = ["-balance", "customer_name", "id"]

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

    @property
    def status_flag(self) -> str:
        if self.balance <= 0 or not self.next_due_date:
            return "clear"
        today = timezone.localdate()
        if self.next_due_date < today:
            return "overdue"
        reminder_days = int(getattr(settings, "NASIYA_REMINDER_DAYS", 2))
        if self.next_due_date <= today + timedelta(days=reminder_days):
            return "due_soon"
        return "ok"

    @property
    def available_credit(self) -> int:
        return max(0, int(self.credit_limit) - int(self.balance))

    def __str__(self) -> str:
        return f"{self.customer_name} ({self.phone}, bal={self.balance})"


class CreditTransaction(models.Model):
    class TxType(models.TextChoices):
        DEBT_ADD = "debt_add", "Qarz yozildi"
        REPAYMENT = "repayment", "To'lov qabul qilindi"
        ADJUSTMENT = "adjustment", "Tuzatish"

    class PaymentMethod(models.TextChoices):
        NONE = "", "—"
        CASH = "cash", "Naqd"
        CARD = "card", "Karta"
        TRANSFER = "transfer", "O'tkazma"

    account = models.ForeignKey(CreditAccount, on_delete=models.PROTECT, related_name="transactions")
    tx_type = models.CharField(max_length=16, choices=TxType.choices, db_index=True)
    amount = models.BigIntegerField()  # + adds debt, - reduces debt
    balance_after = models.PositiveBigIntegerField()
    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices, blank=True, default="")
    order = models.ForeignKey(
        "orders.Order",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="credit_transactions",
    )
    pos_sale = models.ForeignKey(
        "pos.PosSale",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="credit_transactions",
    )
    shift = models.ForeignKey(
        "pos.CashShift",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="nasiya_transactions",
    )
    note = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_credit_transactions",
    )
    override_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_credit_overrides",
    )
    idempotency_key = models.CharField(max_length=128, null=True, blank=True, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = CreditAppendOnlyQuerySet.as_manager()

    class Meta:
        db_table = "nasiya_credit_transactions"
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("CreditTransaction records are append-only and cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("CreditTransaction records are append-only and cannot be deleted.")

    def __str__(self) -> str:
        return f"CreditTx({self.account_id} {self.tx_type} {self.amount:+d} bal={self.balance_after})"
