"""Phase 5 (Production Ops): SMS adapter gating — SMS_ENABLED=false is a strict no-op."""

import logging

import pytest

from apps.notifications.sms import (
    ConsoleSmsAdapter,
    EskizSmsAdapter,
    get_sms_adapter,
    send_sms,
)


def test_sms_disabled_by_default(settings):
    assert settings.SMS_ENABLED is False
    result = send_sms("+998901112233", "Salom")
    assert result["status"] == "disabled"
    assert "SMS_ENABLED=false" in result["reason"]


def test_sms_disabled_even_with_eskiz_provider_and_credentials(settings, monkeypatch):
    settings.SMS_ENABLED = False
    settings.SMS_PROVIDER = "eskiz"
    settings.ESKIZ_EMAIL = "owner@example.com"
    settings.ESKIZ_PASSWORD = "secret"

    def _must_not_send(self, phone, message):
        raise AssertionError("Eskiz adapter must never run while SMS_ENABLED=false")

    monkeypatch.setattr(EskizSmsAdapter, "send_sms", _must_not_send)
    assert send_sms("+998901112233", "Salom")["status"] == "disabled"


def test_factory_defaults_to_console(settings):
    settings.SMS_ENABLED = False
    settings.SMS_PROVIDER = "eskiz"
    assert isinstance(get_sms_adapter(), ConsoleSmsAdapter)
    settings.SMS_ENABLED = True
    settings.SMS_PROVIDER = "console"
    assert isinstance(get_sms_adapter(), ConsoleSmsAdapter)
    settings.SMS_PROVIDER = "eskiz"
    assert isinstance(get_sms_adapter(), EskizSmsAdapter)


def test_console_adapter_logs_when_enabled(settings, caplog):
    settings.SMS_ENABLED = True
    settings.SMS_PROVIDER = "console"
    with caplog.at_level(logging.INFO, logger="apps.notifications.sms"):
        result = send_sms("+998901112233", "Buyurtmangiz tayyor")
    assert result == {"status": "sent", "provider": "console", "phone": "+998901112233"}
    assert "Buyurtmangiz tayyor" in caplog.text


def test_eskiz_stub_skips_without_credentials(settings):
    settings.SMS_ENABLED = True
    settings.SMS_PROVIDER = "eskiz"
    settings.ESKIZ_EMAIL = ""
    settings.ESKIZ_PASSWORD = ""
    result = send_sms("+998901112233", "Salom")
    assert result["status"] == "skipped"
    assert result["provider"] == "eskiz"


def test_eskiz_stub_with_credentials_performs_no_network(settings, monkeypatch):
    settings.SMS_ENABLED = True
    settings.SMS_PROVIDER = "eskiz"
    settings.ESKIZ_EMAIL = "owner@example.com"
    settings.ESKIZ_PASSWORD = "secret"

    def _no_network(*args, **kwargs):
        raise AssertionError("Eskiz stub must not perform network calls")

    monkeypatch.setattr("httpx.Client", _no_network)
    monkeypatch.setattr("httpx.post", _no_network)
    result = send_sms("+998901112233", "Salom")
    assert result["status"] == "stub"
    assert result["provider"] == "eskiz"


def test_empty_phone_or_message_skipped(settings):
    settings.SMS_ENABLED = True
    settings.SMS_PROVIDER = "console"
    assert send_sms("", "Salom")["status"] == "skipped"
    assert send_sms("+998901112233", "  ")["status"] == "skipped"
