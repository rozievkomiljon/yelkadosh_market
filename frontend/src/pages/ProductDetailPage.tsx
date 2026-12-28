import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Calendar, Heart, ShoppingCart, Zap } from 'lucide-react';
import { api } from '../lib/api';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { useCart } from '../lib/cart';
import { useAuth } from '../lib/auth';
import { useToast } from '../lib/toast';
import {
  formatDateUz,
  formatSom,
  getDaysUntilExpiry,
  getDiscountPercent,
  getEffectivePrice,
  getOriginalPrice,
} from '../lib/format';
import { Badge, Button, Skeleton } from '../components/ui';
import { getStockBadgeInfo, ProductMedia, QtyStepper } from '../components/domain';

export const ProductDetailPage: React.FC = () => {
  const { slug = '' } = useParams<{ slug: string }>();
  const { locale, t, pick } = useI18n();
  const { getQuantity, addItem, setQuantity } = useCart();
  const { isAuthenticated, openAuthModal } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [activeImage, setActiveImage] = useState<string | null>(null);

  const { data: product, isLoading, isError } = useQuery({
    queryKey: ['product', slug],
    queryFn: () => api.getProduct(slug),
    enabled: Boolean(slug),
  });

  usePageMeta(
    product
      ? `${pick(product.name_uz, product.name_ru)} — ${t.brand.name}`
      : `${t.seo.productFallbackTitle} — ${t.brand.name}`,
    (product && pick(product.description_uz, product.description_ru)) || t.seo.catalogDescription,
  );

  const { data: favorites = [] } = useQuery({
    queryKey: ['favorites'],
    queryFn: () => api.getFavorites(),
    enabled: isAuthenticated,
  });

  const isFavorite = product ? favorites.some((f) => f.id === product.id) || Boolean(product.is_favorite) : false;

  const favMutation = useMutation({
    mutationFn: async (productId: number) => {
      if (isFavorite) {
        await api.removeFavorite(productId);
        return false;
      }
      await api.addFavorite(productId);
      return true;
    },
    onSuccess: (added) => {
      void queryClient.invalidateQueries({ queryKey: ['favorites'] });
      showToast(added ? t.product.favoriteAdd : t.product.favoriteRemove, 'success');
    },
    onError: () => showToast(t.common.errorGeneric, 'error'),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Skeleton className="mb-6 h-10 w-32" />
        <div className="grid grid-cols-1 gap-8 md:grid-cols-2">
          <Skeleton className="aspect-square rounded-3xl" />
          <div className="space-y-4">
            <Skeleton className="h-6 w-1/3" />
            <Skeleton className="h-10 w-4/5" />
            <Skeleton className="h-8 w-1/2" />
            <Skeleton className="h-24 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        </div>
      </div>
    );
  }

  if (isError || !product) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h1 className="font-display text-2xl font-extrabold text-brand-ink">{t.product.notFound}</h1>
        <p className="mt-2 text-sm text-brand-body">{t.product.notFoundDesc}</p>
        <Link to="/catalog" className="mt-6 inline-block">
          <Button leftIcon={<ArrowLeft className="h-4 w-4" />}>{t.nav.catalog}</Button>
        </Link>
      </div>
    );
  }

  const name = pick(product.name_uz, product.name_ru);
  const description = pick(product.description_uz, product.description_ru);
  const categorySlug =
    product.category_slug ||
    (typeof product.category === 'object' && product.category ? product.category.slug : undefined);
  const images = [product.image, ...(product.gallery || [])].filter(
    (img): img is string => Boolean(img),
  );
  const shownImage = activeImage && images.includes(activeImage) ? activeImage : product.image;
  const effectivePrice = getEffectivePrice(product);
  const originalPrice = getOriginalPrice(product);
  const discountPercent = getDiscountPercent(product);
  const savings = originalPrice ? originalPrice - effectivePrice : 0;
  const daysToExpiry = getDaysUntilExpiry(product.nearest_expiry_date);
  const isExpiringSoon = daysToExpiry !== null && daysToExpiry >= 0 && daysToExpiry <= 3;
  const stockBadge = getStockBadgeInfo(product.stock, t.stock);
  const qty = getQuantity(product.id);

  const calories = product.nutrition?.calories ?? product.calories;
  const protein = product.nutrition?.protein ?? product.protein;
  const fat = product.nutrition?.fat ?? product.fat;
  const carbs = product.nutrition?.carbs ?? product.carbs;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <Link
        to="/catalog"
        className="mb-6 inline-flex min-h-[44px] items-center gap-2 rounded-xl px-2 text-sm font-semibold text-brand-body transition-colors hover:bg-white hover:text-brand-ink"
      >
        <ArrowLeft className="h-4 w-4" />
        <span>{t.common.back}</span>
      </Link>

      <div className="grid grid-cols-1 gap-8 rounded-3xl border border-brand-border bg-white p-5 shadow-card md:grid-cols-2 md:p-8">
        {/* Gallery */}
        <div>
          <ProductMedia
            src={shownImage}
            alt={name}
            categorySlug={categorySlug}
            className="aspect-square w-full rounded-2xl border border-brand-border"
          />
          {images.length > 1 && (
            <div className="mt-3 flex gap-2.5 overflow-x-auto pb-1 no-scrollbar">
              {images.map((img, idx) => (
                <button
                  key={`${img}-${idx}`}
                  type="button"
                  onClick={() => setActiveImage(img)}
                  className={`h-16 w-16 shrink-0 overflow-hidden rounded-xl border-2 transition-colors ${
                    shownImage === img ? 'border-brand-green' : 'border-brand-border'
                  }`}
                >
                  <img src={img} alt={`${name} ${idx + 1}`} className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Details */}
        <div className="flex flex-col">
          <div className="flex flex-wrap gap-2">
            <Badge variant={stockBadge.variant}>
              {stockBadge.label}
              {product.stock > 0 ? ` · ${product.stock} ${t.common.pcs}` : ''}
            </Badge>
            {discountPercent > 0 && <Badge variant="discount">-{discountPercent}%</Badge>}
            {product.is_flash_sale && (
              <Badge
                variant="dark"
                icon={<Zap className="h-3.5 w-3.5 fill-brand-amber text-brand-amber" />}
              >
                {t.stock.flashSale}
              </Badge>
            )}
          </div>

          <h1 className="mt-4 font-display text-2xl font-extrabold leading-tight text-brand-ink sm:text-3xl">
            {name}
          </h1>

          {product.unit_label && (
            <p className="mt-1 text-sm font-medium text-brand-body">{product.unit_label}</p>
          )}

          <div className="mt-5 flex flex-wrap items-baseline gap-3">
            <span className="font-display text-3xl font-extrabold text-brand-ink tabular-nums">
              {formatSom(effectivePrice, locale)}
            </span>
            {originalPrice && (
              <span className="text-lg font-medium text-slate-400 line-through tabular-nums">
                {formatSom(originalPrice, locale)}
              </span>
            )}
            {savings > 0 && (
              <Badge variant="success" className="tabular-nums">
                {t.stock.saveAmount}: {formatSom(savings, locale)}
              </Badge>
            )}
          </div>

          {product.nearest_expiry_date && (
            <div
              className={`mt-5 flex items-center gap-2.5 rounded-2xl border px-4 py-3 text-sm font-medium ${
                isExpiringSoon && daysToExpiry === 0
                  ? 'border-red-200 bg-brand-danger-soft text-red-950'
                  : 'border-amber-200 bg-brand-amber-soft text-amber-950'
              }`}
            >
              <Calendar className="h-5 w-5 shrink-0" />
              <span>
                {t.product.expiryInfo}:{' '}
                <strong>{formatDateUz(product.nearest_expiry_date, locale)}</strong>
                {isExpiringSoon && (
                  <strong className="ml-1.5">
                    ({daysToExpiry === 0
                      ? t.stock.expiresToday
                      : `${daysToExpiry} ${t.stock.expiresInDays}`})
                  </strong>
                )}
              </span>
            </div>
          )}

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <div className="flex-1 min-w-[200px]">
              {qty > 0 ? (
                <QtyStepper
                  value={qty}
                  max={product.stock}
                  fullWidth
                  decrementLabel={t.orders.qtyDec}
                  incrementLabel={t.orders.qtyInc}
                  onChange={(next) => setQuantity(product.id, next)}
                />
              ) : (
                <Button
                  size="lg"
                  fullWidth
                  disabled={product.stock <= 0}
                  onClick={() => addItem(product, 1)}
                  leftIcon={<ShoppingCart className="h-5 w-5" />}
                >
                  {product.stock <= 0 ? t.stock.outOfStock : t.catalog.addToCart}
                </Button>
              )}
            </div>

            <Button
              size="lg"
              variant="outline"
              onClick={() => {
                if (!isAuthenticated) {
                  openAuthModal();
                  return;
                }
                favMutation.mutate(product.id);
              }}
              aria-label={isFavorite ? t.product.favoriteRemove : t.product.favoriteAdd}
            >
              <Heart
                className={`h-5 w-5 ${isFavorite ? 'fill-brand-danger text-brand-danger' : ''}`}
              />
            </Button>
          </div>

          {description && (
            <div className="mt-6 border-t border-brand-border pt-5">
              <h2 className="font-display text-sm font-bold text-brand-ink">{t.product.description}</h2>
              <p className="mt-2 text-sm leading-relaxed text-brand-body">{description}</p>
            </div>
          )}

          {/* Nutrition grid */}
          <div className="mt-6 rounded-2xl border border-brand-border bg-brand-surface p-4">
            <h2 className="mb-3 font-display text-sm font-bold text-brand-ink">
              {t.product.nutritionTitle}
            </h2>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {[
                { label: t.product.calories, value: calories ?? '—', unit: t.product.kcal },
                { label: t.product.protein, value: protein ?? '—', unit: t.product.gram },
                { label: t.product.fat, value: fat ?? '—', unit: t.product.gram },
                { label: t.product.carbs, value: carbs ?? '—', unit: t.product.gram },
              ].map((cell) => (
                <div
                  key={cell.label}
                  className="rounded-xl border border-slate-200 bg-white p-3 text-center"
                >
                  <p className="text-xs font-medium text-slate-500">{cell.label}</p>
                  <p className="mt-1 font-display text-lg font-extrabold text-brand-ink tabular-nums">
                    {cell.value}
                    {cell.value !== '—' && (
                      <span className="ml-0.5 text-xs font-semibold text-slate-500">
                        {cell.unit}
                      </span>
                    )}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
