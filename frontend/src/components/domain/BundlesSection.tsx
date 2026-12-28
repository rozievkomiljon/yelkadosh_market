import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Gift, ShoppingCart } from 'lucide-react';
import type { Bundle, Product } from '../../types';
import { api } from '../../lib/api';
import { useCart } from '../../lib/cart';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { formatSom } from '../../lib/format';
import { Badge, Button, Skeleton } from '../ui';
import { ProductMedia } from './ProductMedia';

export const BundlesSection: React.FC = () => {
  const { locale, t, pick } = useI18n();
  const { addItem, openCart } = useCart();
  const { showToast } = useToast();

  const { data: bundles = [], isLoading } = useQuery({
    queryKey: ['bundles'],
    queryFn: () => api.getBundles(),
    staleTime: 60_000,
  });

  const handleAddBundle = (bundle: Bundle) => {
    if (!bundle.is_available) return;
    for (const item of bundle.items) {
      const product: Product = {
        id: item.product_id,
        slug: item.slug,
        name_uz: item.name_uz,
        name_ru: item.name_ru,
        price: item.price,
        stock: item.available_stock,
        unit_label: item.unit,
        image: item.image,
      };
      addItem(product, item.quantity);
    }
    showToast(
      `${t.bundles.added} · ${t.bundles.savingsLabel}: ${formatSom(bundle.savings_amount, locale)}`,
      'success',
    );
    openCart();
  };

  if (isLoading) {
    return (
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {Array.from({ length: 2 }).map((_, i) => (
            <Skeleton key={i} className="h-56 w-full rounded-3xl" />
          ))}
        </div>
      </section>
    );
  }

  if (bundles.length === 0) return null;

  return (
    <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="mb-5 flex items-center gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
          <Gift className="h-6 w-6" />
        </span>
        <div>
          <h2 className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
            {t.bundles.title}
          </h2>
          <p className="text-sm text-brand-body">{t.bundles.subtitle}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {bundles.map((bundle) => (
          <article
            key={bundle.id}
            className="flex flex-col overflow-hidden rounded-3xl border border-brand-border bg-white shadow-card sm:flex-row"
          >
            <ProductMedia
              src={bundle.image}
              alt={pick(bundle.title_uz, bundle.title_ru)}
              className="h-40 w-full shrink-0 sm:h-auto sm:w-44"
            />
            <div className="flex flex-1 flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <h3 className="font-display text-lg font-bold text-brand-ink">
                  {pick(bundle.title_uz, bundle.title_ru)}
                </h3>
                {bundle.savings_amount > 0 && (
                  <Badge variant="discount">
                    {t.bundles.savingsLabel}: {formatSom(bundle.savings_amount, locale)}
                  </Badge>
                )}
              </div>
              <p className="mt-1 line-clamp-2 text-sm text-brand-body">
                {pick(bundle.desc_uz, bundle.desc_ru)}
              </p>

              <ul className="mt-3 space-y-1 text-xs text-brand-body">
                {bundle.items.map((item) => (
                  <li key={item.product_id} className="flex items-center justify-between gap-2">
                    <span className="truncate">
                      {pick(item.name_uz, item.name_ru)} × {item.quantity}
                    </span>
                    <span className="shrink-0 tabular-nums text-slate-400">
                      {formatSom(item.line_total, locale)}
                    </span>
                  </li>
                ))}
              </ul>

              <div className="mt-4 flex items-end justify-between gap-3">
                <div className="tabular-nums">
                  {bundle.original_total > bundle.bundle_price && (
                    <p className="text-xs text-slate-400 line-through">
                      {formatSom(bundle.original_total, locale)}
                    </p>
                  )}
                  <p className="font-display text-xl font-extrabold text-brand-ink">
                    {formatSom(bundle.bundle_price, locale)}
                  </p>
                </div>
                <Button
                  size="sm"
                  leftIcon={<ShoppingCart className="h-4 w-4" />}
                  disabled={!bundle.is_available}
                  onClick={() => handleAddBundle(bundle)}
                  data-testid={`bundle-add-${bundle.id}`}
                >
                  {bundle.is_available ? t.bundles.addBtn : t.bundles.unavailable}
                </Button>
              </div>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
};
