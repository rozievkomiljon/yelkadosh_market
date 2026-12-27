import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.utils import normalize_phone


def generate_user_qr() -> str:
    return f"YM-U-{uuid.uuid4().hex[:12].upper()}"


class UserManager(BaseUserManager):
    def create_user(self, phone: str, password: str | None = None, **extra_fields):
        normalized = normalize_phone(phone)
        if not normalized:
            raise ValueError("Phone number is required.")
        extra_fields.setdefault("role", User.Role.CUSTOMER)
        extra_fields.setdefault("is_active", True)
        user = self.model(phone=normalized, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("role", User.Role.OWNER)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_verified", True)
        extra_fields.setdefault("full_name", "Do'kon egasi")
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(phone=phone, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "Customer"
        STAFF = "staff", "Staff"
        OWNER = "owner", "Owner"

    class Language(models.TextChoices):
        UZ = "uz", "O'zbek"
        RU = "ru", "Русский"

    class AuthProvider(models.TextChoices):
        LOCAL = "local", "Local"
        OTP = "otp", "OTP"
        TELEGRAM = "telegram", "Telegram"

    phone = models.CharField(max_length=24, unique=True, db_index=True)
    full_name = models.CharField(max_length=150, blank=True, default="")
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.CUSTOMER, db_index=True)
    language = models.CharField(max_length=4, choices=Language.choices, default=Language.UZ)
    telegram_id = models.BigIntegerField(null=True, blank=True, unique=True, db_index=True)
    telegram_username = models.CharField(max_length=100, blank=True, default="")
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    auth_provider = models.CharField(max_length=16, choices=AuthProvider.choices, default=AuthProvider.LOCAL)
    qr_code = models.CharField(max_length=64, unique=True, default=generate_user_qr)
    pos_pin_hash = models.CharField(max_length=128, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "accounts_users"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        if not self.qr_code:
            self.qr_code = generate_user_qr()
        super().save(*args, **kwargs)

    def set_pos_pin(self, raw_pin: str) -> None:
        self.pos_pin_hash = make_password(str(raw_pin).strip())

    def check_pos_pin(self, raw_pin: str) -> bool:
        if not self.pos_pin_hash or not raw_pin:
            return False
        return check_password(str(raw_pin).strip(), self.pos_pin_hash)

    @property
    def cashback_balance(self) -> int:
        from apps.loyalty.services import get_cashback_balance

        return get_cashback_balance(self)

    def __str__(self) -> str:
        return f"{self.full_name or self.phone} ({self.role})"


class OTPRequest(models.Model):
    phone = models.CharField(max_length=24, db_index=True)
    code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_otp_requests"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    def __str__(self) -> str:
        return f"OTP({self.phone}, used={self.is_used})"
