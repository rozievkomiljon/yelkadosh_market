"""Application configuration powered by Pydantic BaseSettings."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    bot_token: str = Field(default="", alias="BOT_TOKEN")
    bot_username: str = Field(default="yelkadosh_market_bot", alias="BOT_USERNAME")
    bot_mode: Literal["polling", "webhook"] = Field(default="polling", alias="BOT_MODE")

    webhook_base_url: str = Field(default="", alias="WEBHOOK_BASE_URL")
    webhook_secret: str = Field(default="", alias="WEBHOOK_SECRET")
    webhook_path: str = Field(default="/tg/webhook", alias="WEBHOOK_PATH")

    notify_host: str = Field(default="0.0.0.0", alias="NOTIFY_HOST")
    notify_port: int = Field(default=8081, alias="NOTIFY_PORT")

    django_internal_url: str = Field(
        default="http://backend:8000/api/v1/internal",
        alias="DJANGO_INTERNAL_URL",
    )
    internal_service_key: str = Field(default="", alias="INTERNAL_SERVICE_KEY")

    staff_group_chat_id: int = Field(default=0, alias="STAFF_GROUP_CHAT_ID")
    owner_telegram_ids: Annotated[list[int], NoDecode] = Field(
        default_factory=list,
        alias="OWNER_TELEGRAM_IDS",
    )

    request_timeout_seconds: float = Field(default=10.0, alias="REQUEST_TIMEOUT_SECONDS")
    throttle_rate_seconds: float = Field(default=0.5, alias="THROTTLE_RATE_SECONDS")
    default_lang: Literal["uz", "ru"] = Field(default="uz", alias="DEFAULT_LANG")

    store_phone: str = Field(default="+998 90 000 00 00", alias="STORE_PHONE")
    store_address: str = Field(default="Shahre Kord", alias="STORE_ADDRESS")
    store_hours: str = Field(default="08:00–23:00", alias="STORE_HOURS")
    store_instagram: str = Field(default="@yelkadosh_market_", alias="STORE_INSTAGRAM")
    site_url: str = Field(default="", alias="SITE_URL")

    # Optional AI Sales Assistant (disabled cleanly when absent)
    ai_bot_enabled: bool = Field(default=False, alias="AI_BOT_ENABLED")
    llm_provider: str = Field(default="openai", alias="LLM_PROVIDER")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_base_url: str = Field(default="https://api.openai.com/v1", alias="LLM_BASE_URL")
    llm_timeout_seconds: float = Field(default=8.0, alias="LLM_TIMEOUT_SECONDS")

    @field_validator("bot_mode", mode="before")
    @classmethod
    def _normalize_bot_mode(cls, value: Any) -> str:
        if value is None:
            return "polling"
        return str(value).strip().lower() or "polling"

    @field_validator("staff_group_chat_id", mode="before")
    @classmethod
    def _parse_staff_chat_id(cls, value: Any) -> int:
        if value is None or str(value).strip() == "":
            return 0
        return int(str(value).strip())

    @field_validator("owner_telegram_ids", mode="before")
    @classmethod
    def _parse_owner_ids(cls, value: Any) -> list[int]:
        if value is None:
            return []
        if isinstance(value, (list, tuple, set)):
            return [int(item) for item in value if str(item).strip() != ""]
        raw = str(value).strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [int(item) for item in parsed if str(item).strip() != ""]
        result: list[int] = []
        for part in raw.split(","):
            token = part.strip()
            if token:
                result.append(int(token))
        return result

    @field_validator("django_internal_url", mode="before")
    @classmethod
    def _strip_internal_url(cls, value: Any) -> str:
        if value is None:
            return "http://backend:8000/api/v1/internal"
        return str(value).strip().rstrip("/")

    @field_validator("webhook_base_url", mode="before")
    @classmethod
    def _strip_webhook_url(cls, value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip().rstrip("/")

    @field_validator("webhook_path", mode="before")
    @classmethod
    def _normalize_webhook_path(cls, value: Any) -> str:
        raw = str(value or "/tg/webhook").strip()
        if not raw.startswith("/"):
            raw = "/" + raw
        return raw


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
