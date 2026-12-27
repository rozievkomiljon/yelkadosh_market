import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, ExternalLink, Heart, ShoppingCart, Zap } from 'lucide-react';
import type { Product } from '../../types';
import { useI18n } from '../../i18n';
import {
  formatDateUz,
  formatSom,
  getDaysUntilExpiry,
  getDiscountPercent,
  getEffectivePrice,
  getOriginalPrice,
} from '../../lib/format';
import { useCart } from '../../lib/cart';
import { Badge, Button, Modal } from '../ui';
import { ProductMedia } from './ProductMedia';
import { QtyStepper } from './QtyStepper';
import { getStockBadgeInfo } from './ProductCard';

export interface ProductDetailModalProps {
  product: Product | null;
  open: boolean;
  onClose: () => void;
  onToggleFavorite?: (product: Product) => void;
  isFavorite?: boolean;
}

export const ProductDetailModal: React.FC<ProductDetailModalProps> = ({
  product,
  open,
  onClose,
  onToggleFavorite,
  isFavorite = false,
}) => {
  const { locale, t, pick } = useI18n();
  const { getQuantity, addItem, setQuantity } = useCart();
  const [activeImage, setActiveImage] = useState<string | null>(null);

  if (!product) return null;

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
  const hasNutrition = Boolean(calories || protein || fat || carbs);

  return (
    <Modal
      open={open}
      onClose={onClose}
      size="lg"
      title={name}
      footer={
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            to={`/products/${product.slug}`}
            onClick={onClose}
            className="touch-target inline-flex items-center gap-1.5 text-sm font-semibold text-brand-green-hover hover:underline"
          >
            <ExternalLink className="h-4 w-4" />
            <span>{t.catalog.quickView}</span>
          </Link>
          <div className="flex items-center gap-2">
            {onToggleFavorite && (
              <Button
                variant="outline"
                onClick={() => onToggleFavorite(product)}
                aria-label={isFavorite ? t.product.favoriteRemove : t.product.favoriteAdd}
                leftIcon={
                  <Heart
                    className={`h-4 w-4 ${isFavorite ? 'fill-brand-danger text-brand-danger' : ''}`}
                  />
                }
              >
                {isFavorite ? t.profile.tabFavorites : t.common.save}
              </Button>
            )}
            {qty > 0 ? (
              <QtyStepper
                value={qty}
                max={product.stock}
                decrementLabel={t.orders.qtyDec}
                incrementLabel={t.orders.qtyInc}
                onChange={(next) => setQuantity(product.id, next)}
              />
            ) : (
              <Button
                variant="primary"
                disabled={product.stock <= 0}
                onClick={() => addItem(product, 1)}
                leftIcon={<ShoppingCart className="h-4 w-4" />}
              >
                {product.stock <= 0 ? t.stock.outOfStock : t.catalog.addToCart}
              </Button>
            )}
          </div>
        </div>
      }
    >
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        <div>
          <ProductMedia
            src={shownImage}
            alt={name}
            categorySlug={categorySlug}
            className="aspect-square w-full rounded-2xl border border-brand-border"
          />
          {images.length > 1 && (
            <div className="mt-2.5 flex gap-2 overflow-x-auto pb-1 no-scrollbar">
              {images.map((img, idx) => (
                <button
                  key={`${img}-${idx}`}
                  type="button"
                  onClick={() => setActiveImage(img)}
                  className={`h-14 w-14 shrink-0 overflow-hidden rounded-xl border-2 transition-colors ${
                    shownImage === img ? 'border-brand-green' : 'border-brand-border'
                  }`}
                >
                  <img src={img} alt={`${name} ${idx + 1}`} className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap gap-1.5">
            <Badge variant={stockBadge.variant}>
              {stockBadge.label}
              {product.stock > 0 ? ` · ${product.stock} ${t.common.pcs}` : ''}
            </Badge>
            {discountPercent > 0 && <Badge variant="discount">-{discountPercent}%</Badge>}
            {product.is_flash_sale && (
              <Badge
                variant="dark"
                icon={<Zap className="h-3 w-3 fill-brand-amber text-brand-amber" />}
              >
                {t.stock.flashSale}
              </Badge>
            )}
          </div>

          <div className="flex flex-wrap items-baseline gap-2.5">
            <span className="font-display text-2xl font-extrabold text-brand-ink tabular-nums">
              {formatSom(effectivePrice, locale)}
            </span>
            {originalPrice && (
              <span className="text-sm text-slate-400 line-through tabular-nums">
                {formatSom(originalPrice, locale)}
              </span>
            )}
            {product.unit_label && (
              <span className="text-sm font-medium text-brand-body">/ {product.unit_label}</span>
            )}
          </div>

          {savings > 0 && (
            <p className="text-xs font-bold text-emerald-700 tabular-nums">
              {t.stock.saveAmount}: {formatSom(savings, locale)}
            </p>
          )}

          {product.nearest_expiry_date && (
            <div
              className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium ${
                isExpiringSoon && daysToExpiry === 0
                  ? 'border-red-200 bg-brand-danger-soft text-red-900'
                  : 'border-amber-200 bg-brand-amber-soft text-amber-900'
              }`}
            >
              <Calendar className="h-4 w-4 shrink-0" />
              <span>
                {t.product.expiryInfo}: <strong>{formatDateUz(product.nearest_expiry_date, locale)}</strong>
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

          {description && <p className="text-sm leading-relaxed text-brand-body">{description}</p>}

          {hasNutrition && (
            <div className="mt-1 rounded-xl border border-brand-border bg-brand-surface p-3">
              <p className="mb-2 text-xs font-semibold text-brand-ink">{t.product.nutritionTitle}</p>
              <div className="grid grid-cols-4 gap-2 text-center">
                <div className="rounded-lg bg-white p-2 border border-slate-100">
                  <p className="text-[11px] text-slate-500">{t.product.calories}</p>
                  <p className="mt-0.5 text-sm font-bold text-brand-ink tabular-nums">
                    {calories ?? '—'}
                  </p>
                </div>
                <div className="rounded-lg bg-white p-2 border border-slate-100">
                  <p className="text-[11px] text-slate-500">{t.product.protein}</p>
                  <p className="mt-0.5 text-sm font-bold text-brand-ink tabular-nums">
                    {protein ?? '—'}
                  </p>
                </div>
                <div className="rounded-lg bg-white p-2 border border-slate-100">
                  <p className="text-[11px] text-slate-500">{t.product.fat}</p>
                  <p className="mt-0.5 text-sm font-bold text-brand-ink tabular-nums">
                    {fat ?? '—'}
                  </p>
                </div>
                <div className="rounded-lg bg-white p-2 border border-slate-100">
                  <p className="text-[11px] text-slate-500">{t.product.carbs}</p>
                  <p className="mt-0.5 text-sm font-bold text-brand-ink tabular-nums">
                    {carbs ?? '—'}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
};
