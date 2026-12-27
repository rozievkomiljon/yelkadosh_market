from datetime import time, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.catalog.models import Category, Product, StockBatch
from apps.loyalty.models import CashbackTransaction, PromoCode
from apps.loyalty.services import record_cashback_transaction
from apps.orders.models import PickupSlot


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def owner_user(db):
    user = User.objects.create_user(
        phone="+998901112233",
        password="Owner123!",
        full_name="Test Owner",
        role=User.Role.OWNER,
        is_verified=True,
        is_staff=True,
        is_superuser=True,
        telegram_id=100001,
    )
    return user


@pytest.fixture
def staff_user(db):
    user = User.objects.create_user(
        phone="+998902223344",
        password="Staff123!",
        full_name="Test Staff",
        role=User.Role.STAFF,
        is_verified=True,
        is_staff=True,
        telegram_id=100002,
    )
    return user


@pytest.fixture
def customer_user(db):
    user = User.objects.create_user(
        phone="+998903334455",
        password="Customer123!",
        full_name="Test Customer",
        role=User.Role.CUSTOMER,
        is_verified=True,
        telegram_id=100003,
    )
    record_cashback_transaction(
        user=user,
        tx_type=CashbackTransaction.TxType.ADJUSTMENT,
        amount=15000,
        note="Initial test cashback",
    )
    return user


def auth_headers(user) -> dict:
    token = RefreshToken.for_user(user).access_token
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


@pytest.fixture
def category(db):
    return Category.objects.create(
        slug="sabzavot-meva",
        name_uz="Sabzavot va mevalar",
        name_ru="Овощи и фрукты",
        icon="carrot",
        sort_order=1,
    )


@pytest.fixture
def product_fefo(db, category):
    today = timezone.localdate()
    product = Product.objects.create(
        slug="pomidor-test",
        category=category,
        name_uz="Pomidor",
        name_ru="Помидор",
        desc_uz="Yangi pomidor",
        desc_ru="Свежие помидоры",
        unit="kg",
        price=20000,
        old_price=25000,
        is_flash_sale=True,
        is_popular=True,
    )
    # Expired batch (must NEVER be allocated)
    StockBatch.objects.create(
        product=product, quantity=50, expiry_date=today - timedelta(days=1), cost_price=12000
    )
    # Expiring soon batch (allocated first)
    b1 = StockBatch.objects.create(
        product=product, quantity=3, expiry_date=today + timedelta(days=2), cost_price=13000
    )
    # Later batch (allocated second)
    b2 = StockBatch.objects.create(
        product=product, quantity=10, expiry_date=today + timedelta(days=10), cost_price=14000
    )
    product._test_batches = (b1, b2)
    return product


@pytest.fixture
def product_low(db, category):
    today = timezone.localdate()
    product = Product.objects.create(
        slug="qaymoq-low",
        category=category,
        name_uz="Qaymoq",
        name_ru="Сливки",
        unit="dona",
        price=15000,
    )
    StockBatch.objects.create(
        product=product, quantity=2, expiry_date=today + timedelta(days=1), cost_price=10000
    )
    return product


@pytest.fixture
def pickup_slot(db):
    return PickupSlot.objects.create(
        code="express",
        label_uz="Tezkor 20–30 daq",
        label_ru="Экспресс 20–30 мин",
        start_time=time(8, 0),
        end_time=time(23, 0),
        max_orders=50,
        is_express=True,
    )


@pytest.fixture
def promo_yelka10(db):
    return PromoCode.objects.create(
        code="YELKA10",
        discount_percent=10,
        min_subtotal=0,
        is_active=True,
        valid_until=timezone.now() + timedelta(days=30),
    )
