from django.db.models import Q
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import LocalizedBadRequest, LocalizedNotFound
from apps.core.i18n import tr
from apps.core.permissions import IsOwner, IsStaffOrOwner

from .models import GoodsReceipt, Supplier
from .serializers import (
    GoodsReceiptCreateUpdateSerializer,
    GoodsReceiptPostSerializer,
    GoodsReceiptSerializer,
    SupplierSerializer,
)
from .services import (
    create_goods_receipt,
    import_catalog_file,
    post_goods_receipt,
    update_goods_receipt,
)


class SupplierListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = Supplier.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search) | Q(contact_person__icontains=search))
        return Response(SupplierSerializer(qs, many=True).data)

    def post(self, request):
        serializer = SupplierSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supplier = serializer.save()
        return Response(SupplierSerializer(supplier).data, status=status.HTTP_201_CREATED)


class SupplierDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT", "DELETE"):
            return [IsOwner()]
        return [IsStaffOrOwner()]

    def get(self, request, pk: int):
        supplier = Supplier.objects.filter(pk=pk).first()
        if not supplier:
            raise LocalizedNotFound(tr("Yetkazib beruvchi topilmadi.", "Поставщик не найден."))
        return Response(SupplierSerializer(supplier).data)

    def patch(self, request, pk: int):
        supplier = Supplier.objects.filter(pk=pk).first()
        if not supplier:
            raise LocalizedNotFound(tr("Yetkazib beruvchi topilmadi.", "Поставщик не найден."))
        serializer = SupplierSerializer(supplier, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class GoodsReceiptListCreateView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        qs = GoodsReceipt.objects.select_related("supplier", "created_by", "posted_by").prefetch_related(
            "items__product"
        )
        status_filter = (request.query_params.get("status") or "").strip().lower()
        if status_filter in (GoodsReceipt.Status.DRAFT, GoodsReceipt.Status.POSTED):
            qs = qs.filter(status=status_filter)
        supplier_id = (request.query_params.get("supplier_id") or "").strip()
        if supplier_id.isdigit():
            qs = qs.filter(supplier_id=int(supplier_id))
        return Response(GoodsReceiptSerializer(qs[:100], many=True).data)

    def post(self, request):
        serializer = GoodsReceiptCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        receipt = create_goods_receipt(
            supplier_id=data["supplier_id"],
            invoice_number=data.get("invoice_number", ""),
            note=data.get("note", ""),
            items=data["items"],
            actor=request.user,
        )
        return Response(GoodsReceiptSerializer(receipt).data, status=status.HTTP_201_CREATED)


class GoodsReceiptDetailView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request, pk: int):
        receipt = (
            GoodsReceipt.objects.select_related("supplier", "created_by", "posted_by")
            .prefetch_related("items__product")
            .filter(pk=pk)
            .first()
        )
        if not receipt:
            raise LocalizedNotFound(tr("Kirim hujjati topilmadi.", "Приходная накладная не найдена."))
        return Response(GoodsReceiptSerializer(receipt).data)

    def patch(self, request, pk: int):
        serializer = GoodsReceiptCreateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        receipt = update_goods_receipt(
            receipt_id=pk,
            supplier_id=data["supplier_id"],
            invoice_number=data.get("invoice_number", ""),
            note=data.get("note", ""),
            items=data["items"],
        )
        return Response(GoodsReceiptSerializer(receipt).data)


class GoodsReceiptPostView(APIView):
    permission_classes = [IsStaffOrOwner]

    def post(self, request, pk: int):
        serializer = GoodsReceiptPostSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt = post_goods_receipt(
            receipt_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(GoodsReceiptSerializer(receipt).data)


class CatalogBulkImportView(APIView):
    permission_classes = [IsOwner]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            raise LocalizedBadRequest(
                tr("Excel (.xlsx) yoki CSV (.csv) faylni yuklang.", "Загрузите файл Excel (.xlsx) или CSV (.csv).")
            )
        mode = (request.query_params.get("mode") or request.data.get("mode") or "dry_run").strip().lower()
        reason = (request.data.get("reason") or "").strip()
        result = import_catalog_file(
            file_obj=upload,
            filename=upload.name,
            mode=mode,
            actor=request.user,
            reason=reason,
        )
        return Response(result, status=status.HTTP_200_OK)
