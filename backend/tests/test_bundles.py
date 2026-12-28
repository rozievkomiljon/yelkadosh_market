"""Phase 2 (Growth v2): ready-made combos — availability, cache invalidation, admin CRUD & RBAC."""

import pytest
from django.core.cache import cache

from apps.audit.models import AuditLog
from apps.catalog.models import Bundle, BundleItem, StockBatch
from apps.catalog.services import BUNDLES_CACHE_KEY

from .conftest import auth_headers

pytestmark = pytest.mark.django_db


@pytest.fixture
def bundle(db, product_fefo, product_low):
    b = Bundle.objects.create(
        title_uz="Nonushta to'plami",
        title_ru="Набор Завтрак",
        bundle_price=30000,
        is_active=True,
    )
    BundleItem.objects.create(bundle=b, product=product_fefo, quantity=2)
    BundleItem.objects.create(bundle=b, product=product_low, quantity=1)
    return b


def test_public_bundles_list_totals_and_savings(api_client, bundle, product_fefo, product_low):
    resp = api_client.get("/api/v1/bundles/")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    entry = data[0]
    expected_total = product_fefo.price * 2 + product_low.price * 1
    assert entry["original_total"] == expected_total
    assert entry["bundle_price"] == 30000
    assert entry["savings_amount"] == expected_total - 30000
    assert entry["is_available"] is True
    assert len(entry["items"]) == 2
    assert {i["product_id"] for i in entry["items"]} == {product_fefo.id, product_low.id}


def test_bundle_availability_reflects_live_fefo_stock(api_client, bundle, product_low):
    assert api_client.get("/api/v1/bundles/").json()[0]["is_available"] is True
    # Deplete the only valid batch of a component -> bundle must become unavailable live.
    StockBatch.objects.filter(product=product_low).update(quantity=0)
    assert api_client.get("/api/v1/bundles/").json()[0]["is_available"] is False


def test_bundle_inactive_component_marks_unavailable(api_client, bundle, product_low):
    product_low.is_active = False
    product_low.save()
    entry = api_client.get("/api/v1/bundles/").json()[0]
    assert entry["is_available"] is False


def test_bundle_cache_invalidated_on_save_and_delete(api_client, bundle):
    assert len(api_client.get("/api/v1/bundles/").json()) == 1
    assert cache.get(BUNDLES_CACHE_KEY) is not None

    bundle.is_active = False
    bundle.save()
    assert api_client.get("/api/v1/bundles/").json() == []

    bundle.is_active = True
    bundle.save()
    assert len(api_client.get("/api/v1/bundles/").json()) == 1

    bundle.delete()
    assert api_client.get("/api/v1/bundles/").json() == []


def test_bundle_cache_invalidated_on_item_change(api_client, bundle, product_fefo):
    assert len(api_client.get("/api/v1/bundles/").json()[0]["items"]) == 2
    BundleItem.objects.filter(bundle=bundle, product=product_fefo).delete()
    assert len(api_client.get("/api/v1/bundles/").json()[0]["items"]) == 1


def test_admin_bundle_crud_rbac_and_audit(api_client, owner_user, staff_user, customer_user, product_fefo):
    url = "/api/v1/admin/bundles/"
    payload = {
        "title_uz": "Osh to'plami",
        "title_ru": "Набор Плов",
        "bundle_price": 50000,
        "items": [{"product_id": product_fefo.id, "quantity": 3}],
    }
    # Customer is forbidden.
    assert api_client.post(url, payload, format="json", **auth_headers(customer_user)).status_code == 403
    # Anonymous is forbidden.
    assert api_client.post(url, payload, format="json").status_code in (401, 403)

    # Staff can create.
    resp = api_client.post(url, payload, format="json", **auth_headers(staff_user))
    assert resp.status_code == 201
    bundle_id = resp.json()["id"]
    assert AuditLog.objects.filter(action="bundle_created", entity_id=str(bundle_id)).exists()

    # Owner can update.
    resp = api_client.patch(
        f"{url}{bundle_id}/",
        {"bundle_price": 45000, "reason": "Narx yangilandi"},
        format="json",
        **auth_headers(owner_user),
    )
    assert resp.status_code == 200
    assert resp.json()["bundle_price"] == 45000
    assert AuditLog.objects.filter(action="bundle_updated", entity_id=str(bundle_id)).exists()

    # Owner can delete.
    resp = api_client.delete(f"{url}{bundle_id}/", **auth_headers(owner_user))
    assert resp.status_code == 204
    assert not Bundle.objects.filter(pk=bundle_id).exists()
    assert AuditLog.objects.filter(action="bundle_deleted", entity_id=str(bundle_id)).exists()


def test_bundle_write_validation(api_client, staff_user, product_fefo, product_low):
    url = "/api/v1/admin/bundles/"
    headers = auth_headers(staff_user)
    base = {"title_uz": "X", "title_ru": "Х", "bundle_price": 1000}

    # Empty items rejected.
    resp = api_client.post(url, {**base, "items": []}, format="json", **headers)
    assert resp.status_code == 400

    # Duplicate product rejected.
    resp = api_client.post(
        url,
        {**base, "items": [
            {"product_id": product_fefo.id, "quantity": 1},
            {"product_id": product_fefo.id, "quantity": 2},
        ]},
        format="json",
        **headers,
    )
    assert resp.status_code == 400

    # Inactive product rejected.
    product_low.is_active = False
    product_low.save()
    resp = api_client.post(
        url,
        {**base, "items": [{"product_id": product_low.id, "quantity": 1}]},
        format="json",
        **headers,
    )
    assert resp.status_code == 400
