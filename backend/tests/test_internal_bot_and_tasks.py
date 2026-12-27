import pytest

from apps.notifications.tasks import (
    scan_expiring_batches_task,
    scan_low_stock_task,
    send_nightly_digest_task,
)


@pytest.mark.django_db
def test_health_and_openapi_endpoints(api_client):
    health = api_client.get("/api/v1/health/")
    assert health.status_code == 200
    assert health.data["status"] == "ok"
    assert health.data["db"] == "ok"

    schema = api_client.get("/api/schema/")
    assert schema.status_code == 200

    docs = api_client.get("/api/docs/")
    assert docs.status_code == 200


@pytest.mark.django_db
def test_internal_bot_endpoints_auth_and_flows(
    api_client, settings, customer_user, staff_user, product_fefo, product_low, pickup_slot
):
    settings.INTERNAL_SERVICE_KEY = "test-internal-secret"
    settings.OWNER_TELEGRAM_IDS = [999999]
    headers = {"HTTP_X_INTERNAL_SERVICE_KEY": "test-internal-secret"}

    # Missing / wrong key -> 403
    assert api_client.get("/api/v1/internal/bot/owner/today/").status_code == 403
    assert api_client.get(
        "/api/v1/internal/bot/owner/today/",
        HTTP_X_INTERNAL_SERVICE_KEY="wrong-key",
    ).status_code == 403

    # Create an order
    order_res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": customer_user.full_name,
            "customer_phone": customer_user.phone,
        },
        format="json",
    )
    code = order_res.data["code"]

    # Link Telegram user to order
    link = api_client.post(
        "/api/v1/internal/bot/link/",
        {
            "telegram_id": customer_user.telegram_id,
            "telegram_username": "jasur_tg",
            "order_code": code,
        },
        format="json",
        **headers,
    )
    assert link.status_code == 200
    assert link.data["linked"] is True
    assert link.data["order_code"] == code

    # Catalog deals
    catalog = api_client.get("/api/v1/internal/bot/catalog/?deals=1", **headers)
    assert catalog.status_code == 200
    assert len(catalog.data["products"]) == 1
    assert catalog.data["products"][0]["slug"] == product_fefo.slug

    # Cashback lookup
    cb = api_client.get(
        f"/api/v1/internal/bot/cashback/?telegram_id={customer_user.telegram_id}",
        **headers,
    )
    assert cb.status_code == 200
    assert cb.data["linked"] is True
    assert cb.data["balance"] == 15000

    # Transition blocked for customer telegram_id -> 403
    bad_tr = api_client.post(
        f"/api/v1/internal/bot/orders/{code.lstrip('#')}/transition/",
        {"target_status": "preparing"},
        format="json",
        HTTP_X_TELEGRAM_USER_ID=str(customer_user.telegram_id),
        **headers,
    )
    assert bad_tr.status_code == 403

    # Transition allowed for staff telegram_id -> 200
    ok_tr = api_client.post(
        f"/api/v1/internal/bot/orders/{code.lstrip('#')}/transition/",
        {"target_status": "preparing"},
        format="json",
        HTTP_X_TELEGRAM_USER_ID=str(staff_user.telegram_id),
        **headers,
    )
    assert ok_tr.status_code == 200
    assert ok_tr.data["status"] == "preparing"

    # Transition allowed for OWNER_TELEGRAM_IDS -> 200
    owner_tr = api_client.post(
        f"/api/v1/internal/bot/orders/{code.lstrip('#')}/transition/",
        {"target_status": "ready"},
        format="json",
        HTTP_X_TELEGRAM_USER_ID="999999",
        **headers,
    )
    assert owner_tr.status_code == 200
    assert owner_tr.data["status"] == "ready"

    # Owner today summary
    today_res = api_client.get("/api/v1/internal/bot/owner/today/", **headers)
    assert today_res.status_code == 200
    assert today_res.data["orders_count"] == 1
    assert today_res.data["low_stock_count"] >= 1
    assert today_res.data["expiring_soon_count"] >= 1


@pytest.mark.django_db
def test_celery_beat_scheduled_tasks(settings, product_fefo, product_low, pickup_slot):
    settings.BOT_NOTIFY_URL = ""  # Safely skip HTTP call in unit test

    exp_res = scan_expiring_batches_task()
    assert exp_res["expiring_count"] >= 2
    assert exp_res["notification"]["status"] == "skipped"

    low_res = scan_low_stock_task()
    assert low_res["low_stock_count"] >= 1
    assert any(item["slug"] == product_low.slug for item in low_res["items"])

    nightly_res = send_nightly_digest_task()
    assert "summary" in nightly_res
    assert nightly_res["notification"]["status"] == "skipped"
