from abc import ABC, abstractmethod

from apps.orders.models import Order


class PaymentAdapter(ABC):
    provider: str

    @abstractmethod
    def create_checkout(self, order: Order) -> dict:
        """Return checkout initiation payload (url, provider, amount, order_code)."""

    @abstractmethod
    def handle_webhook(self, request) -> tuple[dict, int]:
        """Verify signature, process event idempotently, and return (body, http_status)."""
