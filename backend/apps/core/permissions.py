import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission

from .i18n import tr


class IsStaffOrOwner(BasePermission):
    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or not user.is_active:
            return False
        return getattr(user, "role", None) in ("staff", "owner")

    @property
    def message(self) -> str:
        return tr(
            "Faqat xodim yoki do'kon egasi uchun ruxsat etilgan.",
            "Доступ разрешён только сотруднику или владельцу магазина.",
        )


class IsOwner(BasePermission):
    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated or not user.is_active:
            return False
        return getattr(user, "role", None) == "owner"

    @property
    def message(self) -> str:
        return tr(
            "Faqat do'kon egasi uchun ruxsat etilgan.",
            "Доступ разрешён только владельцу магазина.",
        )


def check_internal_service_key(request) -> bool:
    expected = getattr(settings, "INTERNAL_SERVICE_KEY", "") or ""
    provided = request.headers.get("X-Internal-Service-Key", "") or ""
    if not expected or not provided:
        return False
    return hmac.compare_digest(provided, expected)


class HasInternalServiceKey(BasePermission):
    def has_permission(self, request, view) -> bool:
        return check_internal_service_key(request)

    @property
    def message(self) -> str:
        return tr(
            "Noto'g'ri ichki xizmat kaliti.",
            "Неверный ключ внутреннего сервиса.",
        )
