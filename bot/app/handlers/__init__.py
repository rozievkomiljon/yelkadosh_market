"""Bot router registration."""

from __future__ import annotations

from aiogram import Router

from .cashback import router as cashback_router
from .catalog import router as catalog_router
from .owner import router as owner_router
from .staff_orders import router as staff_orders_router
from .start import router as start_router


def setup_routers() -> list[Router]:
    """Return routers ordered from highest specificity to fallback FSM handlers."""
    return [
        start_router,
        owner_router,
        staff_orders_router,
        cashback_router,
        catalog_router,
    ]
