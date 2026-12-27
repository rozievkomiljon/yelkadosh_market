from django.db import models
from django.db.models import Q


class PaymentTransaction(models.Model):
    class Provider(models.TextChoices):
        CLICK = "click", "Click"
        PAYME = "payme", "Payme"
        SANDBOX = "sandbox", "Sandbox"

    class State(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        PAID = "paid", "To'langan"
        CANCELLED = "cancelled", "Bekor qilingan"
        REFUNDED = "refunded", "Qaytarilgan"
        FAILED = "failed", "Xato"

    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="payment_transactions")
    provider = models.CharField(max_length=16, choices=Provider.choices, db_index=True)
    external_id = models.CharField(max_length=128, null=True, blank=True, db_index=True)
    prepare_id = models.CharField(max_length=64, blank=True, default="")
    amount = models.PositiveBigIntegerField()  # UZS so'm
    state = models.CharField(max_length=16, choices=State.choices, default=State.PENDING, db_index=True)
    idempotency_key = models.CharField(max_length=128, null=True, blank=True, unique=True, db_index=True)
    raw_payload = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "payments_transactions"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "external_id"],
                condition=Q(external_id__isnull=False),
                name="uniq_payment_provider_external_id",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.provider}:{self.external_id or self.id} ({self.state}, {self.amount})"
