from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import OTPRequest, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("id", "phone", "full_name", "role", "language", "is_verified", "is_active", "telegram_id")
    list_filter = ("role", "is_active", "is_verified", "auth_provider")
    search_fields = ("phone", "full_name", "telegram_username")
    ordering = ("-created_at",)
    fieldsets = (
        (None, {"fields": ("phone", "password")}),
        ("Profile", {"fields": ("full_name", "role", "language", "qr_code")}),
        ("Telegram", {"fields": ("telegram_id", "telegram_username")}),
        ("Status", {"fields": ("auth_provider", "is_verified", "is_active", "is_staff", "is_superuser")}),
        ("Permissions", {"fields": ("groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("phone", "full_name", "role", "password1", "password2")}),
    )


@admin.register(OTPRequest)
class OTPRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "phone", "is_used", "attempts", "expires_at", "created_at")
    list_filter = ("is_used",)
    search_fields = ("phone",)
