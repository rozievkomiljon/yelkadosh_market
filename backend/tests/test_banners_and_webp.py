from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from PIL import Image

from apps.audit.models import AuditLog
from apps.catalog.models import Banner
from apps.catalog.services import BANNERS_CACHE_KEY

from .conftest import auth_headers


def _make_image_upload(name: str, fmt: str, size: tuple[int, int], color=(22, 163, 74)) -> SimpleUploadedFile:
    buf = BytesIO()
    mode = "RGBA" if fmt.upper() == "PNG" else "RGB"
    img = Image.new(mode, size, color=color)
    img.save(buf, format=fmt)
    content_type = f"image/{fmt.lower().replace('jpg', 'jpeg')}"
    return SimpleUploadedFile(name, buf.getvalue(), content_type=content_type)


@pytest.mark.django_db
def test_public_banners_date_gating_and_sorting(api_client):
    cache.clear()
    now = timezone.now()
    active_b = Banner.objects.create(
        title_uz="Faol 2",
        title_ru="Активный 2",
        cta_url="/catalog",
        sort_order=2,
        is_active=True,
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(hours=2),
    )
    active_first = Banner.objects.create(
        title_uz="Faol 1",
        title_ru="Активный 1",
        cta_url="/promos",
        sort_order=1,
        is_active=True,
    )
    Banner.objects.create(
        title_uz="Kelajak",
        title_ru="Будущий",
        sort_order=0,
        is_active=True,
        starts_at=now + timedelta(days=1),
    )
    Banner.objects.create(
        title_uz="Muddati otgan",
        title_ru="Истекший",
        sort_order=0,
        is_active=True,
        ends_at=now - timedelta(minutes=5),
    )
    Banner.objects.create(
        title_uz="Noaktiv",
        title_ru="Неактивный",
        sort_order=0,
        is_active=False,
    )

    resp = api_client.get("/api/v1/banners/")
    assert resp.status_code == 200
    assert [row["id"] for row in resp.data] == [active_first.id, active_b.id]


@pytest.mark.django_db
def test_banners_cache_hit_and_invalidation(api_client, django_assert_num_queries):
    cache.clear()
    banner = Banner.objects.create(
        title_uz="Kesh banner",
        title_ru="Кэш баннер",
        sort_order=1,
        is_active=True,
    )

    # First call populates cache
    r1 = api_client.get("/api/v1/banners/")
    assert r1.status_code == 200
    assert len(r1.data) == 1
    assert cache.get(BANNERS_CACHE_KEY) is not None

    # Second call is served strictly from cache (0 DB queries)
    with django_assert_num_queries(0):
        r2 = api_client.get("/api/v1/banners/")
    assert r2.status_code == 200
    assert r2.data[0]["title_uz"] == "Kesh banner"

    # Saving invalidates cache immediately
    banner.title_uz = "Yangilangan banner"
    banner.save()
    assert cache.get(BANNERS_CACHE_KEY) is None

    r3 = api_client.get("/api/v1/banners/")
    assert r3.status_code == 200
    assert r3.data[0]["title_uz"] == "Yangilangan banner"
    assert cache.get(BANNERS_CACHE_KEY) is not None

    # Deleting invalidates cache immediately
    banner.delete()
    assert cache.get(BANNERS_CACHE_KEY) is None
    r4 = api_client.get("/api/v1/banners/")
    assert r4.status_code == 200
    assert r4.data == []


@pytest.mark.django_db
def test_admin_banners_rbac_and_audit(api_client, customer_user, staff_user, owner_user):
    cache.clear()
    payload = {
        "title_uz": "Yangi aksiya",
        "title_ru": "Новая акция",
        "subtitle_uz": "Haftalik chegirma",
        "subtitle_ru": "Скидка недели",
        "cta_text_uz": "Ko'rish",
        "cta_text_ru": "Смотреть",
        "cta_url": "/promos",
        "bg_color": "#fef3c7",
        "sort_order": 1,
        "is_active": True,
    }

    # Anonymous & customer blocked
    assert api_client.get("/api/v1/admin/banners/").status_code == 401
    assert api_client.post("/api/v1/admin/banners/", payload, format="json").status_code == 401
    assert api_client.get("/api/v1/admin/banners/", **auth_headers(customer_user)).status_code == 403
    assert api_client.post("/api/v1/admin/banners/", payload, format="json", **auth_headers(customer_user)).status_code == 403

    # Staff can create & update
    created = api_client.post("/api/v1/admin/banners/", payload, format="json", **auth_headers(staff_user))
    assert created.status_code == 201
    banner_id = created.data["id"]
    assert created.data["bg_color"] == "#FEF3C7"
    assert AuditLog.objects.filter(action="banner_created", entity_id=str(banner_id)).exists()

    # Create a second banner as owner
    b2 = api_client.post(
        "/api/v1/admin/banners/",
        {**payload, "title_uz": "Ikkinchi banner", "title_ru": "Второй баннер", "sort_order": 2},
        format="json",
        **auth_headers(owner_user),
    )
    assert b2.status_code == 201
    b2_id = b2.data["id"]

    # Update & toggle active
    patched = api_client.patch(
        f"/api/v1/admin/banners/{banner_id}/",
        {"is_active": False},
        format="json",
        **auth_headers(staff_user),
    )
    assert patched.status_code == 200
    assert patched.data["is_active"] is False
    assert AuditLog.objects.filter(action="banner_updated", entity_id=str(banner_id)).exists()

    # Reorder
    reordered = api_client.post(
        "/api/v1/admin/banners/reorder/",
        {"ordered_ids": [b2_id, banner_id]},
        format="json",
        **auth_headers(owner_user),
    )
    assert reordered.status_code == 200
    assert [row["id"] for row in reordered.data] == [b2_id, banner_id]
    assert AuditLog.objects.filter(action="banner_reordered").exists()

    # Delete
    deleted = api_client.delete(f"/api/v1/admin/banners/{banner_id}/", **auth_headers(owner_user))
    assert deleted.status_code == 204
    assert AuditLog.objects.filter(action="banner_deleted", entity_id=str(banner_id)).exists()


@pytest.mark.django_db
def test_banner_validation_blocks_unsafe_url_and_bad_color(api_client, owner_user):
    bad_url = api_client.post(
        "/api/v1/admin/banners/",
        {"title_uz": "Bad", "title_ru": "Bad", "cta_url": "javascript:alert(1)"},
        format="json",
        **auth_headers(owner_user),
    )
    assert bad_url.status_code == 400

    bad_color = api_client.post(
        "/api/v1/admin/banners/",
        {"title_uz": "Bad", "title_ru": "Bad", "bg_color": "red"},
        format="json",
        **auth_headers(owner_user),
    )
    assert bad_color.status_code == 400


@pytest.mark.django_db
def test_webp_optimization_for_banner_and_product_uploads(api_client, staff_user, customer_user, product_fefo, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path

    # Banner upload: 2000x1000 PNG -> WebP width 1400; mobile 1200x900 PNG -> WebP width 800
    desktop_file = _make_image_upload("hero.png", "PNG", (2000, 1000))
    mobile_file = _make_image_upload("hero-mobile.png", "PNG", (1200, 900))
    resp = api_client.post(
        "/api/v1/admin/banners/",
        {
            "title_uz": "WebP banner",
            "title_ru": "WebP баннер",
            "cta_url": "/catalog",
            "bg_color": "#ECFDF5",
            "desktop_image_file": desktop_file,
            "mobile_image_file": mobile_file,
        },
        format="multipart",
        **auth_headers(staff_user),
    )
    assert resp.status_code == 201
    desktop_url = resp.data["desktop_image"]
    mobile_url = resp.data["mobile_image"]
    assert desktop_url.endswith(".webp")
    assert mobile_url.endswith(".webp")

    desktop_path = Path(tmp_path) / desktop_url.replace("/media/", "")
    mobile_path = Path(tmp_path) / mobile_url.replace("/media/", "")
    with Image.open(desktop_path) as d_img:
        assert d_img.format == "WEBP"
        assert d_img.size == (1400, 700)
    with Image.open(mobile_path) as m_img:
        assert m_img.format == "WEBP"
        assert m_img.size == (800, 600)

    # Product image upload: RBAC + 1600x1200 JPEG -> WebP width 800
    prod_file = _make_image_upload("tomato.jpg", "JPEG", (1600, 1200))
    assert (
        api_client.post(
            f"/api/v1/admin/products/{product_fefo.id}/image/",
            {"image": prod_file},
            format="multipart",
            **auth_headers(customer_user),
        ).status_code
        == 403
    )

    prod_file.seek(0)
    prod_resp = api_client.post(
        f"/api/v1/admin/products/{product_fefo.id}/image/",
        {"image": prod_file},
        format="multipart",
        **auth_headers(staff_user),
    )
    assert prod_resp.status_code == 200
    prod_url = prod_resp.data["image_url"]
    assert prod_url.endswith(".webp")
    prod_path = Path(tmp_path) / prod_url.replace("/media/", "")
    with Image.open(prod_path) as p_img:
        assert p_img.format == "WEBP"
        assert p_img.size == (800, 600)
    assert AuditLog.objects.filter(action="product_image_uploaded", entity_id=str(product_fefo.id)).exists()

    # Reject non-image / fake bytes
    fake = SimpleUploadedFile("evil.svg", b"<svg><script>alert(1)</script></svg>", content_type="image/svg+xml")
    bad_resp = api_client.post(
        f"/api/v1/admin/products/{product_fefo.id}/image/",
        {"image": fake},
        format="multipart",
        **auth_headers(staff_user),
    )
    assert bad_resp.status_code == 400


@pytest.mark.django_db
def test_seed_yelkadosh_seeds_three_banners_idempotently():
    call_command("seed_yelkadosh")
    call_command("seed_yelkadosh")
    assert Banner.objects.count() == 3
