import io
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from openpyxl import Workbook

from apps.audit.models import AuditLog
from apps.catalog.models import Product, StockBatch
from apps.procurement.models import GoodsReceipt, Supplier

from .conftest import auth_headers


@pytest.mark.django_db
def test_barcode_lookup_and_search(api_client, product_fefo):
    product_fefo.barcode = "4780012345678"
    product_fefo.sku = "YM-9001"
    product_fefo.save(update_fields=["barcode", "sku"])

    res = api_client.get("/api/v1/products/barcode/4780012345678/")
    assert res.status_code == 200
    assert res.data["id"] == product_fefo.id
    assert res.data["barcode"] == "4780012345678"
    assert res.data["sku"] == "YM-9001"
    assert res.data["available_stock"] == 13
    assert "cost_price" not in res.data

    # SKU fallback lookup
    res_sku = api_client.get("/api/v1/products/barcode/ym-9001/")
    assert res_sku.status_code == 200
    assert res_sku.data["id"] == product_fefo.id

    # Catalog search matches barcode
    res_search = api_client.get("/api/v1/products/?search=4780012345")
    assert res_search.status_code == 200
    assert res_search.data["count"] == 1
    assert res_search.data["results"][0]["id"] == product_fefo.id

    # Missing barcode returns 404
    res_404 = api_client.get("/api/v1/products/barcode/9999999999999/")
    assert res_404.status_code == 404


@pytest.mark.django_db
def test_goods_receipt_draft_post_and_double_post_guard(api_client, staff_user, customer_user, product_fefo):
    # Customer forbidden
    res_cust = api_client.get("/api/v1/admin/suppliers/", **auth_headers(customer_user))
    assert res_cust.status_code == 403

    # Staff creates supplier
    sup_res = api_client.post(
        "/api/v1/admin/suppliers/",
        {"name": "Fergana Fresh MChJ", "phone": "90 555 11 22", "contact_person": "Ali"},
        format="json",
        **auth_headers(staff_user),
    )
    assert sup_res.status_code == 201
    assert sup_res.data["phone"] == "+998905551122"
    supplier_id = sup_res.data["id"]

    exp = (timezone.localdate() + timedelta(days=15)).isoformat()
    initial_batch_count = StockBatch.objects.filter(product=product_fefo).count()

    # Create draft receipt
    receipt_res = api_client.post(
        "/api/v1/admin/goods-receipts/",
        {
            "supplier_id": supplier_id,
            "invoice_number": "INV-2026-01",
            "note": "Ertalabki yetkazma",
            "items": [
                {
                    "product_id": product_fefo.id,
                    "quantity": 25,
                    "cost_price": 14500,
                    "expiry_date": exp,
                    "batch_code": "LOT-A1",
                }
            ],
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert receipt_res.status_code == 201
    assert receipt_res.data["status"] == "draft"
    assert receipt_res.data["code"].startswith("#KR-")
    assert receipt_res.data["total_cost"] == 25 * 14500
    receipt_id = receipt_res.data["id"]

    # Draft does not change StockBatch yet
    assert StockBatch.objects.filter(product=product_fefo).count() == initial_batch_count

    # Post receipt atomically creates StockBatch, updates cost_price, writes AuditLog
    post_res = api_client.post(
        f"/api/v1/admin/goods-receipts/{receipt_id}/post/",
        {"reason": "Yuk tekshirilib qabul qilindi"},
        format="json",
        **auth_headers(staff_user),
    )
    assert post_res.status_code == 200
    assert post_res.data["status"] == "posted"
    assert StockBatch.objects.filter(product=product_fefo).count() == initial_batch_count + 1

    new_batch = StockBatch.objects.filter(product=product_fefo, batch_code="LOT-A1").first()
    assert new_batch is not None
    assert new_batch.quantity == 25
    assert new_batch.cost_price == 14500

    product_fefo.refresh_from_db()
    assert product_fefo.cost_price == 14500

    assert AuditLog.objects.filter(
        action="goods_receipt_posted",
        entity_id=post_res.data["code"],
    ).exists()

    # Double-post is blocked with 409
    dup_res = api_client.post(
        f"/api/v1/admin/goods-receipts/{receipt_id}/post/",
        {"reason": "Retry"},
        format="json",
        **auth_headers(staff_user),
    )
    assert dup_res.status_code == 409
    assert StockBatch.objects.filter(product=product_fefo).count() == initial_batch_count + 1

    # Editing posted receipt is blocked with 409
    edit_res = api_client.patch(
        f"/api/v1/admin/goods-receipts/{receipt_id}/",
        {
            "supplier_id": supplier_id,
            "items": [
                {"product_id": product_fefo.id, "quantity": 5, "cost_price": 10000, "expiry_date": exp}
            ],
        },
        format="json",
        **auth_headers(staff_user),
    )
    assert edit_res.status_code == 409


@pytest.mark.django_db
def test_csv_bulk_import_dry_run_and_commit(api_client, owner_user, staff_user, category, product_fefo):
    product_fefo.barcode = "4780000000111"
    product_fefo.save(update_fields=["barcode"])
    exp = (timezone.localdate() + timedelta(days=30)).isoformat()

    csv_content = (
        "barcode,sku,name_uz,name_ru,category_slug,unit,price,cost_price,quantity,expiry_date\n"
        f"4780000000111,,Pomidor Yangi,Помидор Новый,{category.slug},kg,22000,15000,10,{exp}\n"
        f"4780000000222,SKU-NEW-1,Bodring Yangi,Огурец Свежий,{category.slug},kg,12000,8000,20,{exp}\n"
    ).encode("utf-8")

    # Staff is forbidden from bulk import
    res_staff = api_client.post(
        "/api/v1/admin/catalog/import/?mode=dry_run",
        {"file": SimpleUploadedFile("catalog.csv", csv_content, content_type="text/csv")},
        format="multipart",
        **auth_headers(staff_user),
    )
    assert res_staff.status_code == 403

    # Dry-run writes nothing
    before_count = Product.objects.count()
    dry_res = api_client.post(
        "/api/v1/admin/catalog/import/?mode=dry_run",
        {"file": SimpleUploadedFile("catalog.csv", csv_content, content_type="text/csv")},
        format="multipart",
        **auth_headers(owner_user),
    )
    assert dry_res.status_code == 200
    assert dry_res.data["committed"] is False
    assert dry_res.data["summary"]["created"] == 1
    assert dry_res.data["summary"]["updated"] == 1
    assert dry_res.data["summary"]["invalid"] == 0
    assert Product.objects.count() == before_count
    product_fefo.refresh_from_db()
    assert product_fefo.price == 20000

    # Commit applies updates, creates new product and stock batches, writes AuditLog
    commit_res = api_client.post(
        "/api/v1/admin/catalog/import/?mode=commit",
        {"file": SimpleUploadedFile("catalog.csv", csv_content, content_type="text/csv"), "reason": "Yangi narxlar"},
        format="multipart",
        **auth_headers(owner_user),
    )
    assert commit_res.status_code == 200
    assert commit_res.data["committed"] is True
    assert commit_res.data["summary"]["batches_created"] == 2
    assert Product.objects.count() == before_count + 1

    product_fefo.refresh_from_db()
    assert product_fefo.price == 22000
    assert product_fefo.cost_price == 15000

    created = Product.objects.get(barcode="4780000000222")
    assert created.sku == "SKU-NEW-1"
    assert created.available_stock == 20
    assert AuditLog.objects.filter(action="catalog_bulk_import").exists()


@pytest.mark.django_db
def test_xlsx_import_rejects_invalid_rows_on_commit(api_client, owner_user, category):
    wb = Workbook()
    ws = wb.active
    ws.append(["barcode", "name_uz", "category_slug", "price", "quantity", "expiry_date"])
    ws.append(["4780000000999", "Test Olma", "unknown-category", 50, 5, ""])
    buf = io.BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()

    dry_res = api_client.post(
        "/api/v1/admin/catalog/import/?mode=dry_run",
        {
            "file": SimpleUploadedFile(
                "items.xlsx",
                xlsx_bytes,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        format="multipart",
        **auth_headers(owner_user),
    )
    assert dry_res.status_code == 200
    assert dry_res.data["summary"]["invalid"] == 1
    assert len(dry_res.data["rows"][0]["errors"]) >= 2

    commit_res = api_client.post(
        "/api/v1/admin/catalog/import/?mode=commit",
        {
            "file": SimpleUploadedFile(
                "items.xlsx",
                xlsx_bytes,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        format="multipart",
        **auth_headers(owner_user),
    )
    assert commit_res.status_code == 400
    assert not Product.objects.filter(barcode="4780000000999").exists()
