"""Async httpx client for communicating exclusively with Django internal API."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)
TRANSIENT_STATUS_CODES = frozenset({429, 502, 503, 504})


class InternalAPIError(Exception):
    """Base error raised when Django internal API returns a non-success response."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        payload: Any = None,
    ) -> None:
        super().__init__(message)
        self.detail = message
        self.status_code = status_code
        self.payload = payload


class UnauthorizedAPIError(InternalAPIError):
    """Raised on 401/403 from internal API."""


class NotFoundAPIError(InternalAPIError):
    """Raised on 404 from internal API."""


class ConflictAPIError(InternalAPIError):
    """Raised on 400/409/422 state conflict or validation error from internal API."""


def _extract_error_detail(response: httpx.Response) -> tuple[str, Any]:
    """Extract human-readable error message and parsed payload from HTTP response."""
    payload: Any = None
    try:
        payload = response.json()
    except ValueError:
        text = (response.text or "").strip()
        return text or f"HTTP {response.status_code}", None

    if isinstance(payload, dict):
        for field in ("detail", "error", "message", "non_field_errors"):
            val = payload.get(field)
            if isinstance(val, str) and val.strip():
                return val.strip(), payload
            if isinstance(val, list) and val:
                return "; ".join(str(item) for item in val), payload
        return str(payload), payload
    return str(payload), payload


class DjangoInternalClient:
    """Async HTTP client wrapping `/api/v1/internal/*` endpoints."""

    def __init__(
        self,
        base_url: str,
        internal_service_key: str,
        timeout: float = 10.0,
        max_retries: int = 2,
        retry_backoff: float = 0.25,
        transport: httpx.AsyncBaseTransport | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_service_key = internal_service_key
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff = max(0.0, float(retry_backoff))
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            transport=transport,
        )

    async def __aenter__(self) -> DjangoInternalClient:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the underlying httpx client if owned by this wrapper."""
        if self._owns_client:
            await self._client.aclose()

    def _headers(self, telegram_user_id: int | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "X-Internal-Service-Key": self.internal_service_key,
        }
        if telegram_user_id is not None:
            headers["X-Telegram-User-Id"] = str(int(telegram_user_id))
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        telegram_user_id: int | None = None,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_path = path if path.startswith("/") else f"/{path}"
        url = f"{self.base_url}{normalized_path}"
        allow_retry = method.upper() == "GET"
        response: httpx.Response | None = None
        max_attempts = (self.max_retries + 1) if allow_retry else 1

        for attempt in range(max_attempts):
            try:
                response = await self._client.request(
                    method=method,
                    url=url,
                    headers=self._headers(telegram_user_id=telegram_user_id),
                    params=params,
                    json=json_body,
                )
            except httpx.RequestError as exc:
                if allow_retry and attempt + 1 < max_attempts:
                    await asyncio.sleep(self.retry_backoff * (2**attempt))
                    continue
                logger.warning("Internal API network error on %s %s: %s", method, normalized_path, exc)
                raise InternalAPIError(f"Network error: {exc}") from exc

            if allow_retry and response.status_code in TRANSIENT_STATUS_CODES and attempt + 1 < max_attempts:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 5.0) if retry_after else self.retry_backoff * (2**attempt)
                except ValueError:
                    delay = self.retry_backoff * (2**attempt)
                await asyncio.sleep(delay)
                continue
            break

        assert response is not None

        if response.status_code >= 400:
            detail, payload = _extract_error_detail(response)
            if response.status_code in (401, 403):
                raise UnauthorizedAPIError(detail, response.status_code, payload)
            if response.status_code == 404:
                raise NotFoundAPIError(detail, response.status_code, payload)
            if response.status_code in (400, 409, 422):
                raise ConflictAPIError(detail, response.status_code, payload)
            raise InternalAPIError(detail, response.status_code, payload)

        if not response.content:
            return {}
        try:
            data = response.json()
        except ValueError as exc:
            raise InternalAPIError(
                f"Invalid JSON response from {normalized_path}",
                response.status_code,
            ) from exc
        if isinstance(data, dict):
            return data
        return {"data": data}

    async def link_telegram(
        self,
        telegram_id: int,
        telegram_username: str | None = None,
        order_code: str | None = None,
        phone: str | None = None,
    ) -> dict[str, Any]:
        """Link a Telegram user (and optionally an order or phone) via POST /bot/link/."""
        body: dict[str, Any] = {"telegram_id": int(telegram_id)}
        if telegram_username:
            body["telegram_username"] = telegram_username
        if order_code:
            body["order_code"] = order_code
        if phone:
            body["phone"] = phone
        return await self._request(
            "POST",
            "/bot/link/",
            telegram_user_id=telegram_id,
            json_body=body,
        )

    async def get_catalog(
        self,
        *,
        category: str | None = None,
        search: str | None = None,
        deals: bool = False,
        telegram_user_id: int | None = None,
    ) -> dict[str, Any]:
        """Fetch categories and filtered products via GET /bot/catalog/."""
        params: dict[str, Any] = {}
        if category:
            params["category"] = category
        if search:
            params["search"] = search
        if deals:
            params["deals"] = 1
        return await self._request(
            "GET",
            "/bot/catalog/",
            telegram_user_id=telegram_user_id,
            params=params or None,
        )

    async def get_cashback(self, telegram_id: int) -> dict[str, Any]:
        """Fetch cashback balance and recent transactions via GET /bot/cashback/."""
        return await self._request(
            "GET",
            "/bot/cashback/",
            telegram_user_id=telegram_id,
            params={"telegram_id": int(telegram_id)},
        )

    async def transition_order(
        self,
        order_code: str,
        target_status: str,
        *,
        reason: str | None = None,
        actor_name: str | None = None,
        telegram_user_id: int | None = None,
    ) -> dict[str, Any]:
        """Transition an order status via POST /bot/orders/{code}/transition/."""
        body: dict[str, Any] = {"target_status": target_status}
        if reason:
            body["reason"] = reason
        if actor_name:
            body["actor_name"] = actor_name
        safe_code = quote(order_code.strip(), safe="")
        return await self._request(
            "POST",
            f"/bot/orders/{safe_code}/transition/",
            telegram_user_id=telegram_user_id,
            json_body=body,
        )

    async def get_owner_today(self, telegram_user_id: int | None = None) -> dict[str, Any]:
        """Fetch owner live daily summary via GET /bot/owner/today/."""
        return await self._request(
            "GET",
            "/bot/owner/today/",
            telegram_user_id=telegram_user_id,
        )

    async def create_order_draft(
        self,
        *,
        items: list[dict[str, Any]],
        customer_name: str,
        customer_phone: str,
        note: str = "",
        pickup_slot_id: int | None = None,
        telegram_user_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create Click & Collect draft order via POST /bot/orders/draft/."""
        body: dict[str, Any] = {
            "items": items,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "note": note,
        }
        if pickup_slot_id is not None:
            body["pickup_slot_id"] = int(pickup_slot_id)
        if idempotency_key:
            body["idempotency_key"] = idempotency_key
        return await self._request(
            "POST",
            "/bot/orders/draft/",
            telegram_user_id=telegram_user_id,
            json_body=body,
        )

    async def get_owner_shift(self, telegram_user_id: int | None = None) -> dict[str, Any]:
        """Fetch active cash shifts and today's discrepancies via GET /bot/owner/shift/."""
        return await self._request(
            "GET",
            "/bot/owner/shift/",
            telegram_user_id=telegram_user_id,
        )

    async def get_owner_nasiya(self, telegram_user_id: int | None = None) -> dict[str, Any]:
        """Fetch due/overdue nasiya summary via GET /bot/owner/nasiya/."""
        return await self._request(
            "GET",
            "/bot/owner/nasiya/",
            telegram_user_id=telegram_user_id,
        )

    async def get_owner_profit(self, telegram_user_id: int | None = None) -> dict[str, Any]:
        """Fetch today's true P&L summary via GET /bot/owner/profit/."""
        return await self._request(
            "GET",
            "/bot/owner/profit/",
            telegram_user_id=telegram_user_id,
        )
