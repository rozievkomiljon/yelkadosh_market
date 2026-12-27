import threading
from datetime import timedelta

import pytest
from django.db import OperationalError, close_old_connections
from django.utils import timezone

from apps.catalog.models import StockBatch
from apps.core.exceptions import ConflictError
from apps.orders.models import Order, OrderItemBatch
from apps.orders.services import create_order, transition_order_status

from .conftest import auth_headers


@pytest.mark.django_db
def test_fefo_allocation_and_exact_batch_restore_on_cancel(api_client, product_fefo, pickup_slot, staff_user):
    b1, b2 = product_fefo._test_batches
    assert product_fefo.available_stock == 13  # Expired 50 must be excluded

    # Order 5 units -> takes 3 from b1 (earliest expiry) and 2 from b2
    res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 5}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Sherzod",
            "customer_phone": "+998901231234",
            "payment_method": "pickup",
        },
        format="json",
    )
    assert res.status_code == 201
    code = res.data["code"]
    b1.refresh_from_db()
    b2.refresh_from_db()
    assert b1.quantity == 0
    assert b2.quantity == 8

    # Cancel without reason -> 400
    bad_cancel = api_client.post(
        f"/api/v1/admin/orders/{code.lstrip('#')}/transition/",
        {"target_status": "cancelled", "reason": "   "},
        format="json",
        **auth_headers(staff_user),
    )
    assert bad_cancel.status_code == 400

    # Cancel with reason -> restores exact 3 to b1 and 2 to b2
    good_cancel = api_client.post(
        f"/api/v1/admin/orders/{code.lstrip('#')}/transition/",
        {"target_status": "cancelled", "reason": "Mijoz fikrini o'zgartirdi"},
        format="json",
        **auth_headers(staff_user),
    )
    assert good_cancel.status_code == 200
    assert good_cancel.data["status"] == "cancelled"
    b1.refresh_from_db()
    b2.refresh_from_db()
    assert b1.quantity == 3
    assert b2.quantity == 10
    assert OrderItemBatch.objects.filter(order_item__order__code=code, released=False).count() == 0

    # Double-cancel prevention -> 409
    double_cancel = api_client.post(
        f"/api/v1/admin/orders/{code.lstrip('#')}/transition/",
        {"target_status": "cancelled", "reason": "Again"},
        format="json",
        **auth_headers(staff_user),
    )
    assert double_cancel.status_code == 409


@pytest.mark.django_db
def test_idempotency_key_replay(api_client, product_fefo, pickup_slot):
    payload = {
        "items": [{"product_id": product_fefo.id, "quantity": 2}],
        "pickup_slot_id": pickup_slot.id,
        "customer_name": "Dilshod",
        "customer_phone": "+998904440011",
    }
    first = api_client.post(
        "/api/v1/orders/",
        payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-key-123",
    )
    assert first.status_code == 201
    second = api_client.post(
        "/api/v1/orders/",
        payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY="idem-key-123",
    )
    assert second.status_code == 200
    assert second.data["code"] == first.data["code"]
    assert Order.objects.count() == 1
    assert product_fefo.available_stock == 11


@pytest.mark.django_db
def test_order_state_machine_strict_transitions(api_client, product_fefo, pickup_slot, staff_user):
    res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 1}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Kamola",
            "customer_phone": "+998905559988",
        },
        format="json",
    )
    code = res.data["code"].lstrip("#")

    # Skip received -> ready is forbidden
    skip = api_client.post(
        f"/api/v1/admin/orders/{code}/transition/",
        {"target_status": "ready"},
        format="json",
        **auth_headers(staff_user),
    )
    assert skip.status_code == 409

    # Valid chain: received -> preparing -> ready -> completed
    for next_status in ("preparing", "ready", "completed"):
        step = api_client.post(
            f"/api/v1/admin/orders/{code}/transition/",
            {"target_status": next_status},
            format="json",
            **auth_headers(staff_user),
        )
        assert step.status_code == 200
        assert step.data["status"] == next_status

    # Post-completed transition forbidden
    after = api_client.post(
        f"/api/v1/admin/orders/{code}/transition/",
        {"target_status": "cancelled", "reason": "Too late"},
        format="json",
        **auth_headers(staff_user),
    )
    assert after.status_code == 409


@pytest.mark.django_db
def test_order_detail_token_guard_and_reorder(api_client, product_fefo, pickup_slot):
    res = api_client.post(
        "/api/v1/orders/",
        {
            "items": [{"product_id": product_fefo.id, "quantity": 2}],
            "pickup_slot_id": pickup_slot.id,
            "customer_name": "Umid",
            "customer_phone": "+998901119922",
        },
        format="json",
    )
    bare_code = res.data["code"].lstrip("#")
    token = res.data["tracking_token"]

    # Without token or auth -> 403
    assert api_client.get(f"/api/v1/orders/{bare_code}/").status_code == 403
    # With wrong token -> 403
    assert api_client.get(f"/api/v1/orders/{bare_code}/?token=wrong").status_code == 403
    # With valid token (bare code) -> 200
    ok = api_client.get(f"/api/v1/orders/{bare_code}/?token={token}")
    assert ok.status_code == 200 and ok.data["code"] == res.data["code"]

    # Reorder returns current stock info
    reorder = api_client.post(f"/api/v1/orders/{bare_code}/reorder/?token={token}")
    assert reorder.status_code == 200
    assert reorder.data["items"][0]["can_add"] is True
    assert reorder.data["items"][0]["available_qty"] == 11


@pytest.mark.django_db(transaction=True)
def test_concurrent_stock_reservation_no_oversell(category, pickup_slot):
    from apps.catalog.models import Product

    product = Product.objects.create(
        slug="last-item-race",
        category=category,
        name_uz="Oxirgi dona",
        name_ru="Последний товар",
        unit="dona",
        price=10000,
    )
    StockBatch.objects.create(
        product=product,
        quantity=1,
        expiry_date=timezone.localdate() + timedelta(days=5),
        cost_price=7000,
    )

    barrier = threading.Barrier(2)
    results = []
    lock = threading.Lock()

    def worker(idx: int):
        close_old_connections()
        try:
            barrier.wait()
            order, created = create_order(
                items=[{"product_id": product.id, "quantity": 1}],
                pickup_slot_id=pickup_slot.id,
                customer_name=f"Buyer {idx}",
                customer_phone=f"+99890000000{idx}",
            )
            with lock:
                results.append(("ok", order.code))
        except ConflictError:
            with lock:
                results.append(("conflict", None))
        except OperationalError:
            # SQLite may raise database-is-locked under simultaneous writes
            with lock:
                results.append(("sqlite_locked", None))
        finally:
            close_old_connections()

    t1 = threading.Thread(target=worker, args=(1,))
    t2 = threading.Thread(target=worker, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    ok_count = sum(1 for r, _ in results if r == "ok")
    assert ok_count == 1
    assert product.available_stock == 0
    assert Order.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_pickup_slot_capacity_race_prevents_overbooking(category):
    from datetime import time

    from apps.catalog.models import Product
    from apps.orders.models import PickupSlot

    slot = PickupSlot.objects.create(
        code="race-slot-1",
        label_uz="Race Slot",
        label_ru="Race Slot",
        start_time=time(12, 0),
        end_time=time(13, 0),
        max_orders=1,
        is_active=True,
    )
    product = Product.objects.create(
        slug="slot-race-item",
        category=category,
        name_uz="Ko'p qoldiq",
        name_ru="Много товара",
        unit="dona",
        price=12000,
    )
    StockBatch.objects.create(
        product=product,
        quantity=20,
        expiry_date=timezone.localdate() + timedelta(days=5),
        cost_price=8000,
    )

    barrier = threading.Barrier(2)
    results = []
    lock = threading.Lock()

    def worker(idx: int):
        close_old_connections()
        try:
            barrier.wait()
            order, _ = create_order(
                items=[{"product_id": product.id, "quantity": 1}],
                pickup_slot_id=slot.id,
                customer_name=f"Slot Buyer {idx}",
                customer_phone=f"+99891000000{idx}",
            )
            with lock:
                results.append(("ok", order.code))
        except ConflictError:
            with lock:
                results.append(("conflict", None))
        except OperationalError:
            with lock:
                results.append(("sqlite_locked", None))
        finally:
            close_old_connections()

    t1 = threading.Thread(target=worker, args=(1,))
    t2 = threading.Thread(target=worker, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sum(1 for r, _ in results if r == "ok") == 1
    assert Order.objects.filter(pickup_slot=slot).count() == 1
    assert product.available_stock == 19


@pytest.mark.django_db(transaction=True)
def test_concurrent_cashback_spend_never_goes_negative(category, pickup_slot, customer_user):
    from apps.catalog.models import Product
    from apps.loyalty.models import CashbackTransaction
    from apps.loyalty.services import get_cashback_balance, record_cashback_transaction

    initial_balance = get_cashback_balance(customer_user)
    record_cashback_transaction(
        user=customer_user,
        tx_type=CashbackTransaction.TxType.ADJUSTMENT,
        amount=10000,
        note="Seed race test cashback",
    )
    starting_balance = initial_balance + 10000
    product = Product.objects.create(
        slug="cb-race-item",
        category=category,
        name_uz="Keshbek test",
        name_ru="Тест кешбэка",
        unit="dona",
        price=15000,
    )
    StockBatch.objects.create(
        product=product,
        quantity=10,
        expiry_date=timezone.localdate() + timedelta(days=5),
        cost_price=10000,
    )

    barrier = threading.Barrier(2)
    results = []
    lock = threading.Lock()

    def worker(idx: int):
        close_old_connections()
        try:
            barrier.wait()
            order, _ = create_order(
                items=[{"product_id": product.id, "quantity": 1}],
                pickup_slot_id=pickup_slot.id,
                customer_name=f"CB Buyer {idx}",
                customer_phone=customer_user.phone,
                use_cashback=True,
                user=customer_user,
            )
            with lock:
                results.append(("ok", order.cashback_used))
        except (ConflictError, OperationalError) as exc:
            with lock:
                results.append((type(exc).__name__, 0))
        finally:
            close_old_connections()

    t1 = threading.Thread(target=worker, args=(1,))
    t2 = threading.Thread(target=worker, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    total_spent = sum(used for kind, used in results if kind == "ok")
    assert total_spent <= starting_balance
    assert get_cashback_balance(customer_user) >= 0


@pytest.mark.django_db
def test_fefo_expiry_boundary_and_alerts_threshold(category):
    from apps.analytics.services import get_alerts_data
    from apps.catalog.models import Product

    today = timezone.localdate()
    product = Product.objects.create(
        slug="fefo-boundary",
        category=category,
        name_uz="Muddat chegarasi",
        name_ru="Граница срока",
        unit="dona",
        price=9000,
    )
    StockBatch.objects.create(product=product, quantity=50, expiry_date=today - timedelta(days=1), cost_price=5000)
    b_today = StockBatch.objects.create(product=product, quantity=2, expiry_date=today, cost_price=5000)
    b_edge = StockBatch.objects.create(product=product, quantity=3, expiry_date=today + timedelta(days=3), cost_price=5000)
    b_safe = StockBatch.objects.create(product=product, quantity=4, expiry_date=today + timedelta(days=4), cost_price=5000)

    # Yesterday excluded; today + 3d + 4d included
    assert product.available_stock == 9

    alerts = get_alerts_data()
    expiring_ids = {row["batch_id"] for row in alerts["expiring_soon"]}
    assert b_today.id in expiring_ids
    assert b_edge.id in expiring_ids
    assert b_safe.id not in expiring_ids


@pytest.mark.django_db
def test_cashback_refund_and_earn_are_idempotent(product_fefo, pickup_slot, customer_user, staff_user):
    from apps.loyalty.models import CashbackTransaction
    from apps.loyalty.services import get_cashback_balance, record_cashback_transaction

    initial_balance = get_cashback_balance(customer_user)
    record_cashback_transaction(
        user=customer_user,
        tx_type=CashbackTransaction.TxType.ADJUSTMENT,
        amount=5000,
        note="Initial balance",
    )
    expected_before = initial_balance + 5000

    # Order 1: spend available cashback (capped at order total), then cancel -> exact refund once
    o1, _ = create_order(
        items=[{"product_id": product_fefo.id, "quantity": 1}],
        pickup_slot_id=pickup_slot.id,
        customer_name="CB Refund",
        customer_phone=customer_user.phone,
        use_cashback=True,
        user=customer_user,
    )
    assert o1.cashback_used == min(expected_before, o1.subtotal)
    assert get_cashback_balance(customer_user) == expected_before - o1.cashback_used
    transition_order_status(order_code=o1.code, target_status="cancelled", actor=staff_user, reason="Test cancel")
    assert get_cashback_balance(customer_user) == expected_before
    assert CashbackTransaction.objects.filter(order=o1, tx_type=CashbackTransaction.TxType.REFUND).count() == 1

    # Order 2: complete -> earn 3% strictly once
    o2, _ = create_order(
        items=[{"product_id": product_fefo.id, "quantity": 1}],
        pickup_slot_id=pickup_slot.id,
        customer_name="CB Earn",
        customer_phone=customer_user.phone,
        use_cashback=False,
        user=customer_user,
    )
    transition_order_status(order_code=o2.code, target_status="preparing", actor=staff_user)
    transition_order_status(order_code=o2.code, target_status="ready", actor=staff_user)
    completed = transition_order_status(order_code=o2.code, target_status="completed", actor=staff_user)
    assert completed.cashback_earned == int(o2.total * 0.03)
    assert CashbackTransaction.objects.filter(order=o2, tx_type=CashbackTransaction.TxType.EARN).count() == 1
