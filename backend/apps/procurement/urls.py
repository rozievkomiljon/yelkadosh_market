from django.urls import path

from .views import (
    CatalogBulkImportView,
    GoodsReceiptDetailView,
    GoodsReceiptListCreateView,
    GoodsReceiptPostView,
    SupplierDetailView,
    SupplierListCreateView,
)

urlpatterns = [
    path("admin/suppliers/", SupplierListCreateView.as_view(), name="admin-supplier-list-create"),
    path("admin/suppliers/<int:pk>/", SupplierDetailView.as_view(), name="admin-supplier-detail"),
    path("admin/goods-receipts/", GoodsReceiptListCreateView.as_view(), name="admin-goods-receipt-list-create"),
    path("admin/goods-receipts/<int:pk>/", GoodsReceiptDetailView.as_view(), name="admin-goods-receipt-detail"),
    path("admin/goods-receipts/<int:pk>/post/", GoodsReceiptPostView.as_view(), name="admin-goods-receipt-post"),
    path("admin/catalog/import/", CatalogBulkImportView.as_view(), name="admin-catalog-bulk-import"),
]
