from rest_framework import serializers

from .models import CashbackTransaction


class CashbackTransactionSerializer(serializers.ModelSerializer):
    order_code = serializers.SerializerMethodField()

    class Meta:
        model = CashbackTransaction
        fields = (
            "id",
            "tx_type",
            "amount",
            "balance_after",
            "order_code",
            "note",
            "created_at",
        )

    def get_order_code(self, obj: CashbackTransaction) -> str | None:
        return obj.order.code if obj.order_id else None


class PromoValidateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    subtotal = serializers.IntegerField(min_value=0)
