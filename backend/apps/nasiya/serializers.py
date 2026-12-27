from rest_framework import serializers

from apps.core.utils import normalize_phone

from .models import CreditAccount, CreditTransaction


class CreditAccountSerializer(serializers.ModelSerializer):
    status_flag = serializers.CharField(read_only=True)
    available_credit = serializers.IntegerField(read_only=True)

    class Meta:
        model = CreditAccount
        fields = (
            "id",
            "customer_name",
            "phone",
            "user",
            "telegram_chat_id",
            "credit_limit",
            "balance",
            "available_credit",
            "due_days",
            "next_due_date",
            "status_flag",
            "is_active",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "balance", "created_at", "updated_at")

    def validate_phone(self, value: str) -> str:
        return normalize_phone(value)


class CreditTransactionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    override_by_name = serializers.SerializerMethodField()
    pos_sale_code = serializers.SerializerMethodField()

    class Meta:
        model = CreditTransaction
        fields = (
            "id",
            "account",
            "tx_type",
            "amount",
            "balance_after",
            "payment_method",
            "order",
            "pos_sale",
            "pos_sale_code",
            "shift",
            "note",
            "created_by_name",
            "override_by_name",
            "created_at",
        )

    def get_created_by_name(self, obj: CreditTransaction) -> str:
        if obj.created_by:
            return obj.created_by.full_name or obj.created_by.phone
        return ""

    def get_override_by_name(self, obj: CreditTransaction) -> str:
        if obj.override_by:
            return obj.override_by.full_name or obj.override_by.phone
        return ""

    def get_pos_sale_code(self, obj: CreditTransaction) -> str | None:
        return obj.pos_sale.code if obj.pos_sale else None


class CreditRepaySerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1)
    payment_method = serializers.ChoiceField(choices=["cash", "card", "transfer"], default="cash")
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    shift_id = serializers.IntegerField(required=False, allow_null=True, default=None)


class CreditAdjustSerializer(serializers.Serializer):
    amount = serializers.IntegerField()
    reason = serializers.CharField(max_length=500, allow_blank=False)
