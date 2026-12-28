"""Phase 3 (Growth v2): demand capture — sanitization, dedup grouping, throttling, RBAC & owner alert."""

from unittest.mock import patch

import pytest
from django.core.cache import cache

from apps.audit.models import AuditLog
from apps.catalog.models import ProductRequest

from .conftest import auth_headers

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


def test_create_request_sanitizes_and_normalizes(api_client):
    resp = api_client.post(
        "/api/v1/product-requests/",
        {"query_text": "  grechka\t  yormasi \n", "customer_phone": "901234567", "customer_name": "Ali"},
        format="json",
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["query_text"] == "grechka yormasi"
    assert body["count"] == 1
    assert body["created"] is True
    pr = ProductRequest.objects.get(pk=body["id"])
    assert pr.query_normalized == "grechka yormasi"
    assert pr.customer_phone == "+998901234567"


def test_dedup_groups_same_query_and_increments_count(api_client):
    first = api_client.post("/api/v1/product-requests/", {"query_text": "Grechka"}, format="json")
    assert first.status_code == 201
    second = api_client.post("/api/v1/product-requests/", {"query_text": "grechka"}, format="json")
    assert second.status_code == 200
    assert second.json()["count"] == 2
    assert second.json()["created"] is False
    assert ProductRequest.objects.filter(query_normalized="grechka").count() == 1


def test_short_query_rejected(api_client):
    resp = api_client.post("/api/v1/product-requests/", {"query_text": "a"}, format="json")
    assert resp.status_code == 400


def test_null_byte_rejected(api_client):
    resp = api_client.post("/api/v1/product-requests/", {"query_text": "grechka\x00yorma"}, format="json")
    assert resp.status_code == 400


def test_owner_alert_dispatched(api_client):
    with patch("apps.notifications.dispatcher.dispatch_notification") as mock_dispatch:
        resp = api_client.post(
            "/api/v1/product-requests/",
            {"query_text": "kinoa", "customer_name": "Vali"},
            format="json",
        )
    assert resp.status_code == 201
    mock_dispatch.assert_called_once()
    event, payload = mock_dispatch.call_args[0]
    assert event == "product_request"
    assert payload["query_text"] == "kinoa"
    assert payload["count"] == 1


def test_throttled_after_limit(api_client):
    for i in range(5):
        resp = api_client.post("/api/v1/product-requests/", {"query_text": "grechka"}, format="json")
        assert resp.status_code in (200, 201), f"request {i} unexpectedly throttled"
    resp = api_client.post("/api/v1/product-requests/", {"query_text": "grechka"}, format="json")
    assert resp.status_code == 429


def test_admin_list_and_status_rbac(api_client, staff_user, customer_user):
    pr = ProductRequest.objects.create(query_text="kinoa", query_normalized="kinoa")
    url = "/api/v1/admin/product-requests/"

    assert api_client.get(url, **auth_headers(customer_user)).status_code == 403
    assert api_client.get(url).status_code in (401, 403)

    resp = api_client.get(url, **auth_headers(staff_user))
    assert resp.status_code == 200
    assert any(row["id"] == pr.id for row in resp.json())

    # Status filter
    resp = api_client.get(f"{url}?status=new", **auth_headers(staff_user))
    assert resp.status_code == 200
    assert all(row["status"] == "new" for row in resp.json())

    # PATCH status + audit
    resp = api_client.patch(
        f"{url}{pr.id}/",
        {"status": "ordered", "reason": "Buyurtma berildi"},
        format="json",
        **auth_headers(staff_user),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ordered"
    pr.refresh_from_db()
    assert pr.status == "ordered"
    assert AuditLog.objects.filter(action="product_request_status_updated", entity_id=str(pr.id)).exists()

    # Customer cannot patch
    assert api_client.patch(
        f"{url}{pr.id}/", {"status": "stocked"}, format="json", **auth_headers(customer_user)
    ).status_code == 403
