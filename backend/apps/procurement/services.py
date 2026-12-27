import csv
import io
import re
import zipfile
from datetime import date, datetime
from typing import BinaryIO

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from openpyxl import load_workbook

from apps.audit.services import log_audit
from apps.catalog.models import Category, Product, StockBatch
from apps.core.exceptions import ConflictError, LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.orders.models import OrderSequence

from .models import GoodsReceipt, GoodsReceiptItem, Supplier

MAX_IMPORT_ROWS = 5000
MAX_IMPORT_FILE_BYTES = 5 * 1024 * 1024  # 5 MB compressed/raw upload cap
MAX_XLSX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024  # 25 MB zip-bomb guard


def next_receipt_code() -> str:
    seq, _ = OrderSequence.objects.select_for_update().get_or_create(
        name="goods_receipt",
        defaults={"last_number": 100},
    )
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    return f"#KR-{seq.last_number}"


def _recompute_receipt_total(receipt: GoodsReceipt) -> int:
    total = sum(item.quantity * item.cost_price for item in receipt.items.all())
    receipt.total_cost = int(total)
    receipt.save(update_fields=["total_cost", "updated_at"])
    return int(total)


def create_goods_receipt(*, supplier_id: int, invoice_number: str, note: str, items: list[dict], actor) -> GoodsReceipt:
    with transaction.atomic():
        supplier = Supplier.objects.filter(pk=supplier_id).first()
        if not supplier:
            raise LocalizedNotFound(tr("Yetkazib beruvchi topilmadi.", "Поставщик не найден."))

        product_ids = sorted({int(i["product_id"]) for i in items})
        products = {p.id: p for p in Product.objects.filter(id__in=product_ids)}
        missing = [pid for pid in product_ids if pid not in products]
        if missing:
            raise LocalizedNotFound(
                tr("Ba'zi mahsulotlar topilmadi.", "Некоторые товары не найдены.")
            )

        receipt = GoodsReceipt.objects.create(
            code=next_receipt_code(),
            supplier=supplier,
            status=GoodsReceipt.Status.DRAFT,
            invoice_number=(invoice_number or "").strip(),
            note=(note or "").strip(),
            created_by=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        )
        rows = []
        total = 0
        for row in items:
            qty = int(row["quantity"])
            cost = int(row["cost_price"])
            total += qty * cost
            rows.append(
                GoodsReceiptItem(
                    receipt=receipt,
                    product=products[int(row["product_id"])],
                    quantity=qty,
                    cost_price=cost,
                    expiry_date=row["expiry_date"],
                    batch_code=(row.get("batch_code") or "").strip(),
                )
            )
        GoodsReceiptItem.objects.bulk_create(rows)
        receipt.total_cost = total
        receipt.save(update_fields=["total_cost", "updated_at"])

    return (
        GoodsReceipt.objects.select_related("supplier", "created_by", "posted_by")
        .prefetch_related("items__product")
        .get(pk=receipt.pk)
    )


def update_goods_receipt(*, receipt_id: int, supplier_id: int, invoice_number: str, note: str, items: list[dict]) -> GoodsReceipt:
    with transaction.atomic():
        receipt = GoodsReceipt.objects.select_for_update().filter(pk=receipt_id).first()
        if not receipt:
            raise LocalizedNotFound(tr("Kirim hujjati topilmadi.", "Приходная накладная не найдена."))
        if receipt.status != GoodsReceipt.Status.DRAFT:
            raise ConflictError(
                tr("Tasdiqlangan kirim hujjatini tahrirlab bo'lmaydi.", "Нельзя редактировать проведённую накладную.")
            )
        supplier = Supplier.objects.filter(pk=supplier_id).first()
        if not supplier:
            raise LocalizedNotFound(tr("Yetkazib beruvchi topilmadi.", "Поставщик не найден."))

        product_ids = sorted({int(i["product_id"]) for i in items})
        products = {p.id: p for p in Product.objects.filter(id__in=product_ids)}
        missing = [pid for pid in product_ids if pid not in products]
        if missing:
            raise LocalizedNotFound(tr("Ba'zi mahsulotlar topilmadi.", "Некоторые товары не найдены."))

        receipt.supplier = supplier
        receipt.invoice_number = (invoice_number or "").strip()
        receipt.note = (note or "").strip()
        receipt.items.all().delete()

        rows = []
        total = 0
        for row in items:
            qty = int(row["quantity"])
            cost = int(row["cost_price"])
            total += qty * cost
            rows.append(
                GoodsReceiptItem(
                    receipt=receipt,
                    product=products[int(row["product_id"])],
                    quantity=qty,
                    cost_price=cost,
                    expiry_date=row["expiry_date"],
                    batch_code=(row.get("batch_code") or "").strip(),
                )
            )
        GoodsReceiptItem.objects.bulk_create(rows)
        receipt.total_cost = total
        receipt.save(update_fields=["supplier", "invoice_number", "note", "total_cost", "updated_at"])

    return (
        GoodsReceipt.objects.select_related("supplier", "created_by", "posted_by")
        .prefetch_related("items__product")
        .get(pk=receipt.pk)
    )


def post_goods_receipt(*, receipt_id: int, actor, reason: str = "") -> GoodsReceipt:
    with transaction.atomic():
        receipt = (
            GoodsReceipt.objects.select_for_update()
            .select_related("supplier")
            .filter(pk=receipt_id)
            .first()
        )
        if not receipt:
            raise LocalizedNotFound(tr("Kirim hujjati topilmadi.", "Приходная накладная не найдена."))
        if receipt.status == GoodsReceipt.Status.POSTED:
            raise ConflictError(
                tr("Bu kirim hujjati allaqachon tasdiqlangan.", "Эта приходная накладная уже проведена.")
            )

        receipt_items = list(receipt.items.select_for_update().order_by("product_id", "id"))
        if not receipt_items:
            raise LocalizedBadRequest(
                tr("Kirim hujjatida mahsulotlar yo'q.", "В приходной накладной нет товаров.")
            )

        # Deterministic lock order on Product rows.
        product_ids = sorted({item.product_id for item in receipt_items})
        locked_products = {
            p.id: p
            for p in Product.objects.select_for_update().filter(id__in=product_ids).order_by("id")
        }

        total_cost = 0
        created_batches = []
        for item in receipt_items:
            product = locked_products[item.product_id]
            batch = StockBatch.objects.create(
                product=product,
                quantity=item.quantity,
                expiry_date=item.expiry_date,
                cost_price=item.cost_price,
                batch_code=item.batch_code or receipt.code,
            )
            item.stock_batch = batch
            item.save(update_fields=["stock_batch"])

            if item.cost_price > 0 and product.cost_price != item.cost_price:
                product.cost_price = item.cost_price
                product.save(update_fields=["cost_price", "updated_at"])

            total_cost += item.quantity * item.cost_price
            created_batches.append(
                {
                    "product_id": product.id,
                    "batch_id": batch.id,
                    "quantity": batch.quantity,
                    "cost_price": batch.cost_price,
                    "expiry_date": batch.expiry_date.isoformat(),
                }
            )

        receipt.status = GoodsReceipt.Status.POSTED
        receipt.total_cost = int(total_cost)
        receipt.posted_by = actor if (actor and getattr(actor, "is_authenticated", False)) else None
        receipt.posted_at = timezone.now()
        receipt.save(update_fields=["status", "total_cost", "posted_by", "posted_at", "updated_at"])

        log_audit(
            actor=actor,
            action="goods_receipt_posted",
            entity_type="goods_receipt",
            entity_id=receipt.code,
            old_value={"status": GoodsReceipt.Status.DRAFT},
            new_value={
                "status": GoodsReceipt.Status.POSTED,
                "supplier": receipt.supplier.name,
                "total_cost": receipt.total_cost,
                "batches_count": len(created_batches),
                "batches": created_batches[:25],
            },
            reason=(reason or "").strip() or f"Kirim {receipt.code} tasdiqlandi ({receipt.supplier.name})",
        )

    return (
        GoodsReceipt.objects.select_related("supplier", "created_by", "posted_by")
        .prefetch_related("items__product")
        .get(pk=receipt.pk)
    )


def _normalize_header(raw: object) -> str:
    text = str(raw or "").strip().lower()
    return re.sub(r"[\s\-]+", "_", text)


def _parse_int(raw: object, default: int | None = None) -> int | None:
    if raw is None or str(raw).strip() == "":
        return default
    if isinstance(raw, bool):
        raise ValueError("invalid integer")
    text = str(raw).strip().replace(" ", "").replace(",", ".")
    return int(round(float(text)))


def _parse_bool(raw: object, default: bool = True) -> bool:
    if raw is None or str(raw).strip() == "":
        return default
    val = str(raw).strip().lower()
    if val in ("1", "true", "yes", "ha", "да", "active"):
        return True
    if val in ("0", "false", "no", "yo'q", "yoq", "нет", "inactive"):
        return False
    return default


def _parse_date(raw: object) -> date | None:
    if raw is None or str(raw).strip() == "":
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw
    text = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date: {text}")


def _read_tabular_rows(file_obj: BinaryIO, filename: str) -> list[tuple[int, dict[str, object]]]:
    lower = (filename or "").lower()
    content = file_obj.read(MAX_IMPORT_FILE_BYTES + 1)
    if len(content) > MAX_IMPORT_FILE_BYTES:
        raise LocalizedBadRequest(
            tr("Fayl hajmi 5 MB dan oshmasligi kerak.", "Размер файла не должен превышать 5 МБ.")
        )
    if not content:
        raise LocalizedBadRequest(tr("Fayl bo'sh.", "Файл пуст."))

    if lower.endswith(".xlsx"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > MAX_XLSX_UNCOMPRESSED_BYTES:
                    raise LocalizedBadRequest(
                        tr(
                            "Excel faylining ochilgan hajmi ruxsat etilgan chegaradan katta.",
                            "Распакованный размер файла Excel превышает допустимый лимит.",
                        )
                    )
        except zipfile.BadZipFile as exc:
            raise LocalizedBadRequest(
                tr("Excel fayli buzilgan yoki noto'g'ri formatda.", "Файл Excel повреждён или имеет неверный формат.")
            ) from exc
        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception as exc:
            raise LocalizedBadRequest(
                tr("Excel faylini o'qib bo'lmadi.", "Не удалось прочитать файл Excel.")
            ) from exc
        try:
            ws = wb.active
            iter_rows = ws.iter_rows(values_only=True)
            header_row = next(iter_rows, None)
            if not header_row:
                return []
            headers = [_normalize_header(h) for h in header_row]
            rows: list[tuple[int, dict[str, object]]] = []
            for idx, values in enumerate(iter_rows, start=2):
                if idx - 1 > MAX_IMPORT_ROWS:
                    raise LocalizedBadRequest(
                        tr(
                            f"Bir martada maksimal {MAX_IMPORT_ROWS} qator yuklash mumkin.",
                            f"Максимум {MAX_IMPORT_ROWS} строк за один импорт.",
                        )
                    )
                if not any(v is not None and str(v).strip() != "" for v in values):
                    continue
                row_dict = {headers[i]: values[i] if i < len(values) else None for i in range(len(headers)) if headers[i]}
                rows.append((idx, row_dict))
            return rows
        finally:
            wb.close()

    if lower.endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("cp1251", errors="replace")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        if not reader.fieldnames:
            return []
        rows = []
        for idx, raw_row in enumerate(reader, start=2):
            if idx - 1 > MAX_IMPORT_ROWS:
                raise LocalizedBadRequest(
                    tr(
                        f"Bir martada maksimal {MAX_IMPORT_ROWS} qator yuklash mumkin.",
                        f"Максимум {MAX_IMPORT_ROWS} строк за один импорт.",
                    )
                )
            normalized = {_normalize_header(k): v for k, v in raw_row.items() if k is not None}
            if not any(v is not None and str(v).strip() != "" for v in normalized.values()):
                continue
            rows.append((idx, normalized))
        return rows

    raise LocalizedBadRequest(
        tr("Faqat .csv yoki .xlsx fayllari qo'llab-quvvatlanadi.", "Поддерживаются только файлы .csv или .xlsx.")
    )


def _unique_slug(base_text: str, reserved: set[str]) -> str:
    base = slugify(base_text)[:100] or "product"
    candidate = base
    counter = 2
    while candidate in reserved or Product.objects.filter(slug=candidate).exists():
        candidate = f"{base[:94]}-{counter}"
        counter += 1
    reserved.add(candidate)
    return candidate


def import_catalog_file(
    *,
    file_obj: BinaryIO,
    filename: str,
    mode: str = "dry_run",
    actor=None,
    reason: str = "",
) -> dict:
    clean_mode = (mode or "dry_run").strip().lower()
    if clean_mode not in ("dry_run", "commit"):
        raise LocalizedBadRequest(
            tr("mode faqat 'dry_run' yoki 'commit' bo'lishi kerak.", "mode должен быть 'dry_run' или 'commit'.")
        )

    raw_rows = _read_tabular_rows(file_obj, filename)
    if not raw_rows:
        raise LocalizedBadRequest(tr("Faylda ma'lumot qatorlari topilmadi.", "В файле нет строк с данными."))

    categories_by_slug = {c.slug.lower(): c for c in Category.objects.all()}
    existing_by_barcode = {
        p.barcode.lower(): p for p in Product.objects.exclude(barcode__isnull=True).exclude(barcode="")
    }
    existing_by_sku = {
        p.sku.lower(): p for p in Product.objects.exclude(sku__isnull=True).exclude(sku="")
    }
    existing_by_slug = {p.slug.lower(): p for p in Product.objects.all()}

    seen_barcodes: set[str] = set()
    seen_skus: set[str] = set()
    parsed_entries: list[dict] = []
    preview_rows: list[dict] = []
    created_count = 0
    updated_count = 0
    invalid_count = 0

    for row_num, data in raw_rows:
        errors: list[str] = []
        barcode = str(data.get("barcode") or "").strip() or None
        sku = str(data.get("sku") or "").strip().upper() or None
        slug = str(data.get("slug") or "").strip().lower() or None
        name_uz = str(data.get("name_uz") or "").strip()
        name_ru = str(data.get("name_ru") or name_uz).strip()
        cat_slug = str(data.get("category_slug") or data.get("category") or "").strip().lower()
        unit = str(data.get("unit") or "dona").strip() or "dona"

        if barcode:
            key = barcode.lower()
            if key in seen_barcodes:
                errors.append("Fayl ichida takroriy shtrix-kod")
            seen_barcodes.add(key)
        if sku:
            key = sku.lower()
            if key in seen_skus:
                errors.append("Fayl ichida takroriy SKU")
            seen_skus.add(key)

        target_product = None
        if barcode and barcode.lower() in existing_by_barcode:
            target_product = existing_by_barcode[barcode.lower()]
        elif sku and sku.lower() in existing_by_sku:
            target_product = existing_by_sku[sku.lower()]
        elif slug and slug in existing_by_slug:
            target_product = existing_by_slug[slug]

        # Check cross-product barcode/sku collision on update.
        if target_product:
            if barcode and barcode.lower() in existing_by_barcode and existing_by_barcode[barcode.lower()].id != target_product.id:
                errors.append("Shtrix-kod boshqa mahsulotga biriktirilgan")
            if sku and sku.lower() in existing_by_sku and existing_by_sku[sku.lower()].id != target_product.id:
                errors.append("SKU boshqa mahsulotga biriktirilgan")

        price = None
        old_price = None
        cost_price = None
        quantity = None
        expiry_date = None
        batch_code = str(data.get("batch_code") or "").strip()
        is_active = _parse_bool(data.get("is_active"), default=True)

        try:
            price = _parse_int(data.get("price"))
            if price is not None and price < 100:
                errors.append("Narx kamida 100 so'm bo'lishi kerak")
        except (ValueError, TypeError):
            errors.append("Narx noto'g'ri formatda")

        try:
            old_price = _parse_int(data.get("old_price"))
            if old_price is not None and old_price < 100:
                errors.append("Eski narx kamida 100 so'm bo'lishi kerak")
        except (ValueError, TypeError):
            errors.append("Eski narx noto'g'ri formatda")

        try:
            cost_price = _parse_int(data.get("cost_price"))
            if cost_price is not None and cost_price < 0:
                errors.append("Tannarx manfiy bo'lishi mumkin emas")
        except (ValueError, TypeError):
            errors.append("Tannarx noto'g'ri formatda")

        try:
            quantity = _parse_int(data.get("quantity"))
            if quantity is not None and quantity < 0:
                errors.append("Miqdor manfiy bo'lishi mumkin emas")
        except (ValueError, TypeError):
            errors.append("Miqdor noto'g'ri formatda")

        try:
            expiry_date = _parse_date(data.get("expiry_date"))
        except ValueError:
            errors.append("Yaroqlilik muddati noto'g'ri (YYYY-MM-DD)")

        if quantity and quantity > 0 and expiry_date is None:
            errors.append("Miqdor kiritilganda expiry_date majburiy")

        category = categories_by_slug.get(cat_slug) if cat_slug else None
        if target_product is None:
            if not name_uz:
                errors.append("Yangi mahsulot uchun name_uz majburiy")
            if price is None:
                errors.append("Yangi mahsulot uchun price majburiy")
            if category is None:
                errors.append(f"Kategoriya topilmadi: '{cat_slug or '—'}'")
        elif cat_slug and category is None:
            errors.append(f"Kategoriya topilmadi: '{cat_slug}'")

        if errors:
            invalid_count += 1
            action = "invalid"
        elif target_product is not None:
            updated_count += 1
            action = "update"
        else:
            created_count += 1
            action = "create"

        preview_rows.append(
            {
                "row": row_num,
                "action": action,
                "barcode": barcode,
                "sku": sku,
                "name_uz": name_uz or (target_product.name_uz if target_product else ""),
                "price": price if price is not None else (target_product.price if target_product else None),
                "cost_price": cost_price,
                "quantity": quantity,
                "expiry_date": expiry_date.isoformat() if expiry_date else None,
                "errors": errors,
            }
        )
        if not errors:
            parsed_entries.append(
                {
                    "row": row_num,
                    "action": action,
                    "target_product": target_product,
                    "barcode": barcode,
                    "sku": sku,
                    "slug": slug,
                    "name_uz": name_uz,
                    "name_ru": name_ru,
                    "category": category,
                    "unit": unit,
                    "price": price,
                    "old_price": old_price,
                    "cost_price": cost_price,
                    "quantity": quantity,
                    "expiry_date": expiry_date,
                    "batch_code": batch_code,
                    "is_active": is_active,
                }
            )

    summary = {
        "total": len(preview_rows),
        "created": created_count,
        "updated": updated_count,
        "invalid": invalid_count,
    }

    if clean_mode == "dry_run":
        return {"mode": "dry_run", "committed": False, "summary": summary, "rows": preview_rows}

    if invalid_count > 0:
        raise LocalizedBadRequest(
            tr(
                f"Importda {invalid_count} ta xato qator bor. Avval dry_run xatolarini tuzating.",
                f"В файле импорта {invalid_count} строк с ошибками. Сначала исправьте ошибки.",
            )
        )

    reserved_slugs: set[str] = set()
    batches_created = 0
    with transaction.atomic():
        for entry in parsed_entries:
            if entry["action"] == "create":
                slug_val = entry["slug"] or _unique_slug(entry["name_uz"], reserved_slugs)
                if slug_val in reserved_slugs or Product.objects.filter(slug=slug_val).exists():
                    slug_val = _unique_slug(slug_val, reserved_slugs)
                product = Product.objects.create(
                    slug=slug_val,
                    category=entry["category"],
                    name_uz=entry["name_uz"],
                    name_ru=entry["name_ru"] or entry["name_uz"],
                    unit=entry["unit"],
                    price=entry["price"],
                    old_price=entry["old_price"],
                    cost_price=entry["cost_price"] or 0,
                    barcode=entry["barcode"],
                    sku=entry["sku"],
                    is_active=entry["is_active"],
                )
            else:
                product = Product.objects.select_for_update().get(pk=entry["target_product"].pk)
                update_fields = ["updated_at"]
                if entry["name_uz"]:
                    product.name_uz = entry["name_uz"]
                    update_fields.append("name_uz")
                if entry["name_ru"]:
                    product.name_ru = entry["name_ru"]
                    update_fields.append("name_ru")
                if entry["category"]:
                    product.category = entry["category"]
                    update_fields.append("category")
                if entry["unit"]:
                    product.unit = entry["unit"]
                    update_fields.append("unit")
                if entry["price"] is not None:
                    product.price = entry["price"]
                    update_fields.append("price")
                if entry["old_price"] is not None:
                    product.old_price = entry["old_price"]
                    update_fields.append("old_price")
                if entry["cost_price"] is not None:
                    product.cost_price = entry["cost_price"]
                    update_fields.append("cost_price")
                if entry["barcode"] is not None:
                    product.barcode = entry["barcode"]
                    update_fields.append("barcode")
                if entry["sku"] is not None:
                    product.sku = entry["sku"]
                    update_fields.append("sku")
                product.is_active = entry["is_active"]
                update_fields.append("is_active")
                product.save(update_fields=update_fields)

            if entry["quantity"] and entry["quantity"] > 0 and entry["expiry_date"]:
                StockBatch.objects.create(
                    product=product,
                    quantity=entry["quantity"],
                    expiry_date=entry["expiry_date"],
                    cost_price=entry["cost_price"] if entry["cost_price"] is not None else product.cost_price,
                    batch_code=entry["batch_code"] or f"IMP-{timezone.localdate().strftime('%Y%m%d')}",
                )
                batches_created += 1

        log_audit(
            actor=actor,
            action="catalog_bulk_import",
            entity_type="catalog",
            entity_id=filename or "import",
            old_value=None,
            new_value={**summary, "batches_created": batches_created},
            reason=(reason or "").strip() or f"Excel/CSV import: {filename}",
        )

    return {
        "mode": "commit",
        "committed": True,
        "summary": {**summary, "batches_created": batches_created},
        "rows": preview_rows,
    }
