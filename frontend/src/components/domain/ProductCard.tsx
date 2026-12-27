import React from 'react';
import { Heart, ShoppingCart, Zap } from 'lucide-react';
import type { Product } from '../../types';
import { useI18n } from '../../i18n';
import { formatSom, getDiscountPercent, getEffectivePrice, getOriginalPrice } from '../../lib/format';
import { useCart } from '../../lib/cart';
import { Badge, Button } from '../ui';
import { ProductMedia } from './ProductMedia';
import { QtyStepper } from './QtyStepper';

export interface ProductCardProps {
  product: Product;
  onSelect?: (product: Product) => void;
  onToggleFavorite?: (product: Product) => void;
  isFavorite?: boolean;
}

export function getStockBadgeInfo(
  stock: number,
  labels: { inStock: string; lowStock: string; outOfStock: string },
): { variant: 'success' | 'warning' | 'danger'; label: string } {
  if (stock <= 0) {
    return { variant: 'danger', label: labels.outOfStock };
  }
  if (stock <= 5) {
    return { variant: 'warning', label: labels.lowStock };
  }
  return { variant: 'success', label: labels.inStock };
}

export const ProductCard: React.FC<ProductCardProps> = ({
  product,
  onSelect,
  onToggleFavorite,
  isFavorite = false,
}) => {
  const { locale, t, pick } = useI18n();
  const { getQuantity, addItem, setQuantity } = useCart();

  const name = pick(product.name_uz, product.name_ru);
  const categorySlug =
    product.category_slug ||
    (typeof product.category === 'object' && product.category ? product.category.slug : undefined);
  const categoryName = pick(
    product.category_name_uz ??
      (typeof product.category === 'object' && product.category ? product.category.name_uz : ''),
    product.category_name_ru ??
      (typeof product.category === 'object' && product.category ? product.category.name_ru : ''),
  );

  const effectivePrice = getEffectivePrice(product);
  const originalPrice = getOriginalPrice(product);
  const discountPercent = getDiscountPercent(product);
  const qty = getQuantity(product.id);
  const outOfStock = product.stock <= 0;
  const stockBadge = getStockBadgeInfo(product.stock, t.stock);

  return (
    <article className="group flex h-full flex-col overflow-hidden rounded-card border border-brand-border bg-white shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-card-hover">
      <div className="relative">
        <button
          type="button"
          onClick={() => onSelect?.(product)}
          className="block w-full text-left focus:outline-none"
          aria-label={name}
        >
          <ProductMedia
            src={product.image}
            alt={name}
            categorySlug={categorySlug}
            className="aspect-[4/3] w-full"
          />
        </button>

        <div className="pointer-events-none absolute left-2.5 top-2.5 flex flex-wrap gap-1.5">
          {discountPercent > 0 && (
            <Badge variant="discount" className="tabular-nums shadow-sm">
              -{discountPercent}%
            </Badge>
          )}
          {product.is_flash_sale && (
            <Badge
              variant="dark"
              icon={<Zap className="h-3 w-3 fill-brand-amber text-brand-amber" />}
              className="shadow-sm"
            >
              {t.stock.flashSale}
            </Badge>
          )}
        </div>

        {onToggleFavorite && (
          <button
            type="button"
            onClick={() => onToggleFavorite(product)}
            aria-label={isFavorite ? t.product.favoriteRemove : t.product.favoriteAdd}
            className="touch-target absolute right-2 top-2 inline-flex h-11 w-11 items-center justify-center rounded-full bg-white/90 text-slate-600 shadow-sm backdrop-blur-sm transition-colors hover:bg-white hover:text-brand-danger"
          >
            <Heart
              className={`h-5 w-5 ${isFavorite ? 'fill-brand-danger text-brand-danger' : ''}`}
            />
          </button>
        )}
      </div>

      <div className="flex flex-1 flex-col p-3.5 sm:p-4">
        <div className="mb-1.5 flex items-center justify-between gap-2">
          <Badge variant={stockBadge.variant}>{stockBadge.label}</Badge>
          {product.unit_label && (
            <span className="truncate text-xs font-medium text-slate-500">{product.unit_label}</span>
          )}
        </div>

        {categoryName && (
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 truncate">
            {categoryName}
          </p>
        )}

        <button
          type="button"
          onClick={() => onSelect?.(product)}
          className="mt-1 line-clamp-2 min-h-[2.5rem] text-left font-display text-sm font-bold leading-snug text-brand-ink transition-colors hover:text-brand-green-hover sm:text-[15px]"
        >
          {name}
        </button>

        <div className="mt-auto pt-3">
          <div className="mb-3 flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
            <span className="text-base font-extrabold text-brand-ink tabular-nums sm:text-lg">
              {formatSom(effectivePrice, locale)}
            </span>
            {originalPrice && (
              <span className="text-xs font-medium text-slate-400 line-through tabular-nums">
                {formatSom(originalPrice, locale)}
              </span>
            )}
          </div>

          {qty > 0 ? (
            <QtyStepper
              value={qty}
              max={product.stock}
              fullWidth
              onChange={(next) => setQuantity(product.id, next)}
            />
          ) : (
            <Button
              variant={outOfStock ? 'outline' : 'primary'}
              fullWidth
              disabled={outOfStock}
              onClick={() => addItem(product, 1)}
              leftIcon={<ShoppingCart className="h-4 w-4" />}
            >
              {outOfStock ? t.stock.outOfStock : t.catalog.addToCart}
            </Button>
          )}
        </div>
      </div>
    </article>
  );
};
