"""Public SEO endpoints: dynamic sitemap.xml and robots.txt for search & social crawlers."""

from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.views import View

from apps.catalog.models import Category, Product


def _site_url() -> str:
    return (getattr(settings, "SITE_URL", "") or "").rstrip("/")


class SitemapView(View):
    """Dynamic sitemap covering the storefront, active categories, active products and promos."""

    def get(self, request):
        base = _site_url()
        today = timezone.localdate().isoformat()
        entries: list[tuple[str, str, str, str]] = [
            (f"{base}/", today, "daily", "1.0"),
            (f"{base}/catalog", today, "daily", "0.9"),
            (f"{base}/promos", today, "daily", "0.8"),
            (f"{base}/catalog?is_flash_sale=true", today, "daily", "0.7"),
        ]
        for category in Category.objects.filter(is_active=True).order_by("sort_order", "id"):
            entries.append((f"{base}/catalog?category={category.slug}", today, "weekly", "0.7"))
        for product in Product.objects.filter(is_active=True).order_by("id"):
            lastmod = product.updated_at.date().isoformat() if product.updated_at else today
            entries.append((f"{base}/products/{product.slug}", lastmod, "weekly", "0.8"))

        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        for loc, lastmod, changefreq, priority in entries:
            lines.append("  <url>")
            lines.append(f"    <loc>{escape(loc)}</loc>")
            lines.append(f"    <lastmod>{lastmod}</lastmod>")
            lines.append(f"    <changefreq>{changefreq}</changefreq>")
            lines.append(f"    <priority>{priority}</priority>")
            lines.append("  </url>")
        lines.append("</urlset>")
        return HttpResponse("\n".join(lines) + "\n", content_type="application/xml; charset=utf-8")


class RobotsView(View):
    """robots.txt blocking operator surfaces (/admin, /pos) and the API from crawlers."""

    def get(self, request):
        base = _site_url()
        lines = [
            "User-agent: *",
            "Disallow: /admin",
            "Disallow: /pos",
            "Disallow: /api/",
            "Disallow: /django-admin/",
            "Allow: /",
            "",
            f"Sitemap: {base}/sitemap.xml",
        ]
        return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")
