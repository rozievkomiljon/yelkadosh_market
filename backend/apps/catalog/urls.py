from django.urls import path

from .views import (
    AdminProductQuickDiscountView,
    AdminProductUpdateView,
    AdminStockBatchCreateView,
    CategoryListView,
    ProductBarcodeLookupView,
    ProductDetailView,
    ProductListView,
)

urlpatterns = [
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("products/", ProductListView.as_view(), name="product-list"),
    path("products/barcode/<str:barcode>/", ProductBarcodeLookupView.as_view(), name="product-barcode-lookup"),
    path("products/<slug:slug>/", ProductDetailView.as_view(), name="product-detail"),
    path("admin/products/<int:pk>/quick-discount/", AdminProductQuickDiscountView.as_view(), name="admin-product-quick-discount"),
    path("admin/products/<int:pk>/", AdminProductUpdateView.as_view(), name="admin-product-update"),
    path("admin/stock-batches/", AdminStockBatchCreateView.as_view(), name="admin-stock-batch-create"),
]
