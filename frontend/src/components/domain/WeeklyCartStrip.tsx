import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Plus, RefreshCw, ShoppingCart } from 'lucide-react';
import type { Product } from '../../types';
import { api } from '../../lib/api';
import { useAuth } from '../../lib/auth';
import { useCart } from '../../lib/cart';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { formatSom, getEffectivePrice } from '../../lib/format';
import { Button } from '../ui';

export const WeeklyCartStrip: React.FC = () => {
  const { locale, t, pick } = useI18n();
  const { isAuthenticated } = useAuth();
  const { addItem, openCart } = useCart();
  const { showToast } = useToast();

  const { data } = useQuery({
    queryKey: ['top-items'],
    queryFn: () => api.getTopItems(),
    enabled: isAuthenticated,
    staleTime: 60_000,
  });

  const items = data?.results ?? [];
  if (!isAuthenticated || items.length === 0) return null;

  const handleAddOne = (product: Product) => {
    addItem(product, 1);
    showToast(`${pick(product.name_uz, product.name_ru)} — ${t.weeklyCart.addedOne}`, 'success');
  };

  const handleAddAll = () => {
    for (const product of items) {
      addItem(product, 1);
    }
    showToast(t.weeklyCart.addedAll, 'success');
    openCart();
  };

  return (
    <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="rounded-3xl border border-brand-border bg-white p-5 shadow-card">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
              <RefreshCw className="h-5 w-5" />
            </span>
            <div>
              <h2 className="font-display text-lg font-extrabold text-brand-ink">{t.weeklyCart.title}</h2>
              <p className="text-xs text-brand-body">
                {data?.is_fallback ? t.weeklyCart.subtitlePopular : t.weeklyCart.subtitlePersonal}
              </p>
            </div>
          </div>
          <Button
            size="sm"
            leftIcon={<ShoppingCart className="h-4 w-4" />}
            onClick={handleAddAll}
            data-testid="weekly-cart-add-all"
          >
            {t.weeklyCart.addAllBtn}
          </Button>
        </div>

        <div className="flex gap-2.5 overflow-x-auto pb-1 no-scrollbar">
          {items.map((product) => (
            <div
              key={product.id}
              className="flex w-44 shrink-0 flex-col justify-between rounded-2xl border border-brand-border bg-brand-surface p-3"
            >
              <p className="line-clamp-2 text-sm font-semibold text-brand-ink">
                {pick(product.name_uz, product.name_ru)}
              </p>
              <div className="mt-2 flex items-center justify-between gap-2">
                <span className="text-sm font-bold text-brand-ink tabular-nums">
                  {formatSom(getEffectivePrice(product), locale)}
                </span>
                <button
                  type="button"
                  onClick={() => handleAddOne(product)}
                  aria-label={`${t.catalog.addToCart}: ${pick(product.name_uz, product.name_ru)}`}
                  className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-green text-white transition-colors hover:bg-brand-green-hover"
                >
                  <Plus className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
