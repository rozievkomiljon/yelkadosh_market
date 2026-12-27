from rest_framework import serializers

from apps.core.i18n import tr
from apps.core.utils import normalize_phone

from .models import User


class UserSerializer(serializers.ModelSerializer):
    cashback_balance = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "phone",
            "full_name",
            "role",
            "language",
            "telegram_id",
            "telegram_username",
            "is_verified",
            "cashback_balance",
            "qr_code",
        )
        read_only_fields = (
            "id",
            "phone",
            "role",
            "telegram_id",
            "telegram_username",
            "is_verified",
            "cashback_balance",
            "qr_code",
        )

    def get_cashback_balance(self, obj: User) -> int:
        from apps.loyalty.services import get_cashback_balance

        return get_cashback_balance(obj)


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("full_name", "language")


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=24)

    def validate_phone(self, value: str) -> str:
        normalized = normalize_phone(value)
        if len(normalized) < 10:
            raise serializers.ValidationError(
                tr("Telefon raqami noto'g'ri kiritilgan.", "Некорректный номер телефона.")
            )
        return normalized


class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=24)
    code = serializers.CharField(max_length=6)
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")

    def validate_phone(self, value: str) -> str:
        normalized = normalize_phone(value)
        if len(normalized) < 10:
            raise serializers.ValidationError(
                tr("Telefon raqami noto'g'ri kiritilgan.", "Некорректный номер телефона.")
            )
        return normalized


class LoginSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=24)
    password = serializers.CharField(write_only=True)

    def validate_phone(self, value: str) -> str:
        return normalize_phone(value)


class RegisterSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=24)
    password = serializers.CharField(write_only=True, min_length=6)
    full_name = serializers.CharField(max_length=150)

    def validate_phone(self, value: str) -> str:
        normalized = normalize_phone(value)
        if len(normalized) < 10:
            raise serializers.ValidationError(
                tr("Telefon raqami noto'g'ri kiritilgan.", "Некорректный номер телефона.")
            )
        if User.objects.filter(phone=normalized).exists():
            raise serializers.ValidationError(
                tr("Bu telefon raqami allaqachon ro'yxatdan o'tgan.", "Этот номер телефона уже зарегистрирован.")
            )
        return normalized


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()
