import pytest

from apps.accounts.models import User

from .conftest import auth_headers


@pytest.mark.django_db
def test_register_cannot_escalate_role_and_login_logout(api_client):
    res = api_client.post(
        "/api/v1/auth/register/",
        {
            "phone": "+998909998877",
            "password": "Password123!",
            "full_name": "Ali Valiyev",
            "role": "owner",  # Attempted privilege escalation must be ignored
        },
        format="json",
    )
    assert res.status_code == 201
    assert res.data["user"]["role"] == "customer"
    assert res.data["user"]["is_verified"] is True

    # Verify DB record
    user = User.objects.get(phone="+998909998877")
    assert user.role == "customer"

    # Login
    login = api_client.post(
        "/api/v1/auth/login/",
        {"phone": "+998909998877", "password": "Password123!"},
        format="json",
    )
    assert login.status_code == 200
    assert "access" in login.data and "refresh" in login.data

    # Refresh
    refresh_res = api_client.post(
        "/api/v1/auth/token/refresh/",
        {"refresh": login.data["refresh"]},
        format="json",
    )
    assert refresh_res.status_code == 200
    new_refresh = refresh_res.data["refresh"]

    # Logout blacklists refresh token
    logout = api_client.post(
        "/api/v1/auth/logout/",
        {"refresh": new_refresh},
        format="json",
    )
    assert logout.status_code == 200

    replay = api_client.post(
        "/api/v1/auth/token/refresh/",
        {"refresh": new_refresh},
        format="json",
    )
    assert replay.status_code == 401


@pytest.mark.django_db
def test_otp_request_and_verify_flow(api_client, settings):
    settings.DEBUG = True
    req = api_client.post("/api/v1/auth/otp/request/", {"phone": "+998905551122"}, format="json")
    assert req.status_code == 200
    assert "dev_code" in req.data
    code = req.data["dev_code"]

    verify = api_client.post(
        "/api/v1/auth/otp/verify/",
        {"phone": "+998905551122", "code": code, "full_name": "Madina"},
        format="json",
    )
    assert verify.status_code == 200
    assert verify.data["user"]["is_verified"] is True
    assert verify.data["user"]["full_name"] == "Madina"
    assert verify.data["user"]["role"] == "customer"

    # Reusing OTP must fail
    reuse = api_client.post(
        "/api/v1/auth/otp/verify/",
        {"phone": "+998905551122", "code": code},
        format="json",
    )
    assert reuse.status_code == 400


@pytest.mark.django_db
def test_me_and_favorites_and_patch_cannot_change_role(api_client, customer_user, product_fefo):
    me = api_client.get("/api/v1/me/", **auth_headers(customer_user))
    assert me.status_code == 200
    assert me.data["cashback_balance"] == 15000

    patch = api_client.patch(
        "/api/v1/me/",
        {"full_name": "Jasur Updated", "role": "owner", "language": "ru"},
        format="json",
        **auth_headers(customer_user),
    )
    assert patch.status_code == 200
    assert patch.data["full_name"] == "Jasur Updated"
    assert patch.data["language"] == "ru"
    assert patch.data["role"] == "customer"

    fav_add = api_client.post(
        f"/api/v1/me/favorites/{product_fefo.id}/",
        **auth_headers(customer_user),
    )
    assert fav_add.status_code == 200 and fav_add.data["favorited"] is True

    fav_list = api_client.get("/api/v1/me/favorites/", **auth_headers(customer_user))
    assert len(fav_list.data) == 1
    assert fav_list.data[0]["id"] == product_fefo.id

    fav_del = api_client.delete(
        f"/api/v1/me/favorites/{product_fefo.id}/",
        **auth_headers(customer_user),
    )
    assert fav_del.status_code == 200 and fav_del.data["favorited"] is False


@pytest.mark.django_db
def test_rbac_matrix(api_client, customer_user, staff_user, owner_user, product_fefo):
    # Unauthenticated -> 401
    assert api_client.get("/api/v1/admin/orders/").status_code == 401
    assert api_client.get("/api/v1/admin/dashboard/").status_code == 401
    assert api_client.get("/api/v1/admin/audit-logs/").status_code == 401

    # Customer -> 403
    assert api_client.get("/api/v1/admin/orders/", **auth_headers(customer_user)).status_code == 403
    assert api_client.get("/api/v1/admin/alerts/", **auth_headers(customer_user)).status_code == 403
    assert api_client.get("/api/v1/admin/dashboard/", **auth_headers(customer_user)).status_code == 403
    assert api_client.post(
        f"/api/v1/admin/products/{product_fefo.id}/quick-discount/",
        {"discount_percent": 25, "reason": "Try"},
        format="json",
        **auth_headers(customer_user),
    ).status_code == 403

    # Staff -> allowed on orders/alerts, 403 on owner-only endpoints
    assert api_client.get("/api/v1/admin/orders/", **auth_headers(staff_user)).status_code == 200
    assert api_client.get("/api/v1/admin/alerts/", **auth_headers(staff_user)).status_code == 200
    assert api_client.get("/api/v1/admin/dashboard/", **auth_headers(staff_user)).status_code == 403
    assert api_client.get("/api/v1/admin/audit-logs/", **auth_headers(staff_user)).status_code == 403
    assert api_client.post(
        f"/api/v1/admin/products/{product_fefo.id}/quick-discount/",
        {"discount_percent": 25, "reason": "Try"},
        format="json",
        **auth_headers(staff_user),
    ).status_code == 403

    # Owner -> 200 everywhere
    assert api_client.get("/api/v1/admin/orders/", **auth_headers(owner_user)).status_code == 200
    assert api_client.get("/api/v1/admin/dashboard/", **auth_headers(owner_user)).status_code == 200
    assert api_client.get("/api/v1/admin/audit-logs/", **auth_headers(owner_user)).status_code == 200


@pytest.mark.django_db
def test_accept_language_uz_vs_ru(api_client, product_fefo, pickup_slot):
    # Insufficient stock message in UZ (default)
    res_uz = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 99}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Test",
            "customer_phone": "+998901111111",
        },
        format="json",
        HTTP_ACCEPT_LANGUAGE="uz",
    )
    assert res_uz.status_code == 409
    assert "zaxira yetarli emas" in res_uz.data["detail"].lower()

    # Same error in RU
    res_ru = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 99}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Test",
            "customer_phone": "+998901111111",
        },
        format="json",
        HTTP_ACCEPT_LANGUAGE="ru",
    )
    assert res_ru.status_code == 409
    assert "недостаточно остатка" in res_ru.data["detail"].lower()
