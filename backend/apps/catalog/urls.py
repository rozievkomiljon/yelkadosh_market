from django.urls import path

from .views import (
    AdminBannerDetailView,
    AdminBannerListCreateView,
    AdminBannerReorderView,
    AdminProductImageUploadView,
    AdminProductQuickDiscountView,
    AdminProductUpdateView,
    AdminStockBatchCreateView,
    BannerListView,
    CategoryListView,
    ProductBarcodeLookupView,
    ProductDetailView,
    ProductListView,
)

urlpatterns = [
    path("banners/", BannerListView.as_view(), name="banner-list"),
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("products/", ProductListView.as_view(), name="product-list"),
    path("products/barcode/<str:barcode>/", ProductBarcodeLookupView.as_view(), name="product-barcode-lookup"),
    path("products/<slug:slug>/", ProductDetailView.as_view(), name="product-detail"),
    path("admin/banners/", AdminBannerListCreateView.as_view(), name="admin-banner-list-create"),
    path("admin/banners/reorder/", AdminBannerReorderView.as_view(), name="admin-banner-reorder"),
    path("admin/banners/<int:pk>/", AdminBannerDetailView.as_view(), name="admin-banner-detail"),
    path("admin/products/<int:pk>/image/", AdminProductImageUploadView.as_view(), name="admin-product-image-upload"),
    path("admin/products/<int:pk>/quick-discount/", AdminProductQuickDiscountView.as_view(), name="admin-product-quick-discount"),
    path("admin/products/<int:pk>/", AdminProductUpdateView.as_view(), name="admin-product-update"),
    path("admin/stock-batches/", AdminStockBatchCreateView.as_view(), name="admin-stock-batch-create"),
]
