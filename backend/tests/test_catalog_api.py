import pytest

from .conftest import auth_headers


@pytest.mark.django_db
def test_catalog_filters_and_sorting(api_client, category, product_fefo, product_low):
    cats = api_client.get("/api/v1/categories/")
    assert cats.status_code == 200
    assert len(cats.data) == 1
    assert cats.data[0]["product_count"] == 2

    all_prods = api_client.get("/api/v1/products/")
    assert all_prods.status_code == 200
    assert all_prods.data["count"] == 2

    search = api_client.get("/api/v1/products/?search=pomidor")
    assert search.data["count"] == 1
    assert search.data["results"][0]["slug"] == product_fefo.slug

    sale = api_client.get("/api/v1/products/?on_sale=1&sort=discount")
    assert sale.data["count"] == 1
    assert sale.data["results"][0]["discount_percent"] == 20

    asc = api_client.get("/api/v1/products/?sort=price_asc")
    assert asc.data["results"][0]["price"] <= asc.data["results"][1]["price"]

    desc = api_client.get("/api/v1/products/?sort=price_desc")
    assert desc.data["results"][0]["price"] >= desc.data["results"][1]["price"]

    detail = api_client.get(f"/api/v1/products/{product_fefo.slug}/")
    assert detail.status_code == 200
    assert detail.data["available_stock"] == 13
    assert detail.data["stock_status"] == "in_stock"

    detail_low = api_client.get(f"/api/v1/products/{product_low.slug}/")
    assert detail_low.status_code == 200
    assert detail_low.data["stock_status"] == "low_stock"


@pytest.mark.django_db
def test_admin_dashboard_and_alerts(api_client, owner_user, product_fefo, product_low, pickup_slot):
    api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 2}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Dashboard Buyer",
            "customer_phone": "+998907771122",
        },
        format="json",
    )

    dash = api_client.get("/api/v1/admin/dashboard/", **auth_headers(owner_user))
    assert dash.status_code == 200
    assert dash.data["kpis"]["today_orders_count"] == 1
    assert dash.data["kpis"]["today_revenue"] == 40000
    assert len(dash.data["sales_7d"]) == 7
    assert len(dash.data["top_products"]) == 1

    alerts = api_client.get("/api/v1/admin/alerts/", **auth_headers(owner_user))
    assert alerts.status_code == 200
    assert any(item["slug"] == product_low.slug for item in alerts.data["low_stock"])
    assert len(alerts.data["expiring_soon"]) >= 2
