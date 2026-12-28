"""Phase 4 (Growth v2): one-tap "Haftalik savatim" top-items endpoint."""

from uuid import uuid4

import pytest

from apps.catalog.models import StockBatch
from apps.orders.models import Order, OrderItem

from .conftest import auth_headers

pytestmark = pytest.mark.django_db


def _make_order(user, slot, product, qty, status=Order.Status.COMPLETED):
    order = Order.objects.create(
        code=f"YM-T{uuid4().hex[:8].upper()}",
        user=user,
        customer_name=user.full_name,
        customer_phone=user.phone,
        pickup_slot=slot,
        status=status,
        subtotal=product.price * qty,
        total=product.price * qty,
    )
    OrderItem.objects.create(
        order=order,
        product=product,
        product_name_uz=product.name_uz,
        product_name_ru=product.name_ru,
        unit=product.unit,
        unit_price=product.price,
        quantity=qty,
        line_total=product.price * qty,
    )
    return order


def test_top_items_requires_auth(api_client):
    assert api_client.get("/api/v1/accounts/top-items/").status_code == 401


def test_top_items_personal_ranking(api_client, customer_user, pickup_slot, product_fefo, product_low):
    _make_order(customer_user, pickup_slot, product_low, 3)
    _make_order(customer_user, pickup_slot, product_low, 2)
    _make_order(customer_user, pickup_slot, product_fefo, 1)

    resp = api_client.get("/api/v1/accounts/top-items/", **auth_headers(customer_user))
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_fallback"] is False
    ids = [p["id"] for p in body["results"]]
    assert ids[0] == product_low.id  # most frequently ordered
    assert product_fefo.id in ids


def test_top_items_ignores_cancelled_orders(api_client, customer_user, pickup_slot, product_low):
    _make_order(customer_user, pickup_slot, product_low, 5, status=Order.Status.CANCELLED)
    resp = api_client.get("/api/v1/accounts/top-items/", **auth_headers(customer_user))
    body = resp.json()
    # No valid personal history -> popular fallback, not the cancelled item.
    assert body["is_fallback"] is True


def test_top_items_fallback_popular(api_client, customer_user, product_fefo):
    resp = api_client.get("/api/v1/accounts/top-items/", **auth_headers(customer_user))
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_fallback"] is True
    assert any(p["id"] == product_fefo.id for p in body["results"])


def test_top_items_excludes_out_of_stock(api_client, customer_user, pickup_slot, product_low):
    _make_order(customer_user, pickup_slot, product_low, 2)
    StockBatch.objects.filter(product=product_low).update(quantity=0)
    resp = api_client.get("/api/v1/accounts/top-items/", **auth_headers(customer_user))
    body = resp.json()
    assert all(p["id"] != product_low.id for p in body["results"])
