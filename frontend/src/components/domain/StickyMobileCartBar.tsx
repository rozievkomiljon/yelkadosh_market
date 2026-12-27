import React from 'react';
import { useLocation } from 'react-router-dom';
import { ArrowRight, ShoppingBag } from 'lucide-react';
import { useCart } from '../../lib/cart';
import { useI18n } from '../../i18n';
import { formatSom } from '../../lib/format';

export const StickyMobileCartBar: React.FC = () => {
  const location = useLocation();
  const { itemsCount, openCart, getTotals } = useCart();
  const { locale } = useI18n();

  const allowedRoute =
    location.pathname === '/' ||
    location.pathname.startsWith('/catalog') ||
    location.pathname.startsWith('/promos');

  if (!allowedRoute || itemsCount <= 0) return null;

  const totals = getTotals(false, 0);

  return (
    <div
      data-testid="sticky-mobile-cart-bar"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-emerald-700/20 bg-white/95 p-3 shadow-floating backdrop-blur-md md:hidden"
    >
      <button
        type="button"
        onClick={openCart}
        className="flex min-h-[52px] w-full items-center justify-between gap-3 rounded-2xl bg-brand-green px-4 text-white shadow-sm transition-transform active:scale-[0.99]"
      >
        <div className="flex items-center gap-2.5">
          <span className="inline-flex h-8 min-w-[32px] items-center justify-center rounded-xl bg-white/20 px-2 text-xs font-extrabold tabular-nums">
            <ShoppingBag className="mr-1 h-3.5 w-3.5" />
            {itemsCount}
          </span>
          <span className="font-display text-base font-extrabold tabular-nums">
            {formatSom(totals.total, locale)}
          </span>
        </div>
        <span className="inline-flex items-center gap-1 text-sm font-bold">
          {locale === 'ru' ? 'Оформить' : 'Band qilish'}
          <ArrowRight className="h-4 w-4" />
        </span>
      </button>
    </div>
  );
};
