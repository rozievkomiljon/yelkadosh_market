"""Phase 1 (Growth v2): dynamic sitemap.xml and robots.txt for search & social crawlers."""

import pytest
from django.test import override_settings

from apps.catalog.models import Product

pytestmark = pytest.mark.django_db


def test_sitemap_lists_storefront_categories_and_active_products(client, category, product_fefo):
    inactive = Product.objects.create(
        slug="yashirin-mahsulot",
        category=category,
        name_uz="Yashirin",
        name_ru="Скрытый",
        unit="dona",
        price=1000,
        is_active=False,
    )
    with override_settings(SITE_URL="https://yelkadosh.uz"):
        resp = client.get("/sitemap.xml")

    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("application/xml")
    body = resp.content.decode("utf-8")
    assert body.startswith('<?xml version="1.0" encoding="UTF-8"?>')
    assert '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' in body
    assert "<loc>https://yelkadosh.uz/</loc>" in body
    assert "<loc>https://yelkadosh.uz/catalog</loc>" in body
    assert "<loc>https://yelkadosh.uz/promos</loc>" in body
    assert f"<loc>https://yelkadosh.uz/catalog?category={category.slug}</loc>" in body
    assert f"<loc>https://yelkadosh.uz/products/{product_fefo.slug}</loc>" in body
    assert inactive.slug not in body


def test_sitemap_escapes_query_urls(client, category):
    with override_settings(SITE_URL="https://yelkadosh.uz"):
        resp = client.get("/sitemap.xml")
    body = resp.content.decode("utf-8")
    # The flash-sale promo entry carries a query string; & must be XML-escaped if present.
    assert "is_flash_sale=true" in body
    assert "& " not in body


def test_robots_blocks_operator_and_api_surfaces(client):
    with override_settings(SITE_URL="https://yelkadosh.uz"):
        resp = client.get("/robots.txt")

    assert resp.status_code == 200
    assert resp["Content-Type"].startswith("text/plain")
    body = resp.content.decode("utf-8")
    assert "User-agent: *" in body
    assert "Disallow: /admin" in body
    assert "Disallow: /pos" in body
    assert "Disallow: /api/" in body
    assert "Sitemap: https://yelkadosh.uz/sitemap.xml" in body
