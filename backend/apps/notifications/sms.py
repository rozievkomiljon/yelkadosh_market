"""Provider-agnostic SMS adapters.

Disabled by default (``SMS_ENABLED=false``): ``send_sms`` is a no-op that never
touches the network. When enabled, ``SMS_PROVIDER`` selects the adapter
(``console`` for local logging, ``eskiz`` for the Eskiz.uz stub).
"""

import logging
from abc import ABC, abstractmethod

from django.conf import settings

logger = logging.getLogger(__name__)


class SmsAdapter(ABC):
    provider: str

    @abstractmethod
    def send_sms(self, phone: str, message: str) -> dict:
        """Deliver one SMS and return a result dict with a ``status`` key."""


class ConsoleSmsAdapter(SmsAdapter):
    """Dev/test adapter: logs the message instead of sending it."""

    provider = "console"

    def send_sms(self, phone: str, message: str) -> dict:
        logger.info("[SMS:console] to=%s text=%s", phone, message)
        return {"status": "sent", "provider": self.provider, "phone": phone}


class EskizSmsAdapter(SmsAdapter):
    """Eskiz.uz adapter stub.

    The live HTTP integration (auth token + message send) is intentionally not
    wired yet; it is only reachable when ``SMS_ENABLED=true`` and credentials
    are configured, and it never performs network calls in its current form.
    """

    provider = "eskiz"

    def __init__(self, email: str | None = None, password: str | None = None):
        self.email = (email if email is not None else getattr(settings, "ESKIZ_EMAIL", "")).strip()
        self.password = (
            password if password is not None else getattr(settings, "ESKIZ_PASSWORD", "")
        ).strip()

    def send_sms(self, phone: str, message: str) -> dict:
        if not self.email or not self.password:
            return {
                "status": "skipped",
                "provider": self.provider,
                "reason": "ESKIZ_EMAIL/ESKIZ_PASSWORD not configured",
            }
        logger.warning("[SMS:eskiz] stub invoked to=%s (live API not wired yet)", phone)
        return {"status": "stub", "provider": self.provider, "phone": phone}


def get_sms_adapter() -> SmsAdapter:
    provider = (getattr(settings, "SMS_PROVIDER", "console") or "console").strip().lower()
    if getattr(settings, "SMS_ENABLED", False) and provider == "eskiz":
        return EskizSmsAdapter()
    return ConsoleSmsAdapter()


def send_sms(phone: str, message: str) -> dict:
    """Single entry point for SMS delivery, strictly gated on ``SMS_ENABLED``."""
    if not getattr(settings, "SMS_ENABLED", False):
        return {"status": "disabled", "reason": "SMS_ENABLED=false"}
    phone = (phone or "").strip()
    message = (message or "").strip()
    if not phone or not message:
        return {"status": "skipped", "reason": "empty phone or message"}
    return get_sms_adapter().send_sms(phone, message)
