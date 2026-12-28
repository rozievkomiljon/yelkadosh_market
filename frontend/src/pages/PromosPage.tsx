import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Check, Copy, Flame, Tag, Zap } from 'lucide-react';
import type { Product } from '../types';
import { api } from '../lib/api';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { useToast } from '../lib/toast';
import { Badge, ProductCardSkeleton } from '../components/ui';
import { BundlesSection, ProductCard, ProductDetailModal } from '../components/domain';

function useWeeklyCountdown(): { days: number; hours: number; mins: number; secs: number } {
  const computeRemaining = () => {
    const now = new Date();
    const end = new Date(now);
    const daysUntilSunday = (7 - now.getDay()) % 7 || 7;
    end.setDate(now.getDate() + daysUntilSunday);
    end.setHours(23, 59, 59, 999);
    const diff = Math.max(0, end.getTime() - now.getTime());
    const days = Math.floor(diff / 86_400_000);
    const hours = Math.floor((diff % 86_400_000) / 3_600_000);
    const mins = Math.floor((diff % 3_600_000) / 60_000);
    const secs = Math.floor((diff % 60_000) / 1000);
    return { days, hours, mins, secs };
  };

  const [timeLeft, setTimeLeft] = useState(computeRemaining);

  useEffect(() => {
    const id = window.setInterval(() => setTimeLeft(computeRemaining()), 1000);
    return () => window.clearInterval(id);
  }, []);

  return timeLeft;
}

export const PromosPage: React.FC = () => {
  const { t } = useI18n();
  usePageMeta(`${t.seo.promosTitle} — ${t.brand.name}`, t.seo.promosDescription);
  const { showToast } = useToast();
  const countdown = useWeeklyCountdown();
  const [copied, setCopied] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);

  const { data: flashProducts = [], isLoading: flashLoading } = useQuery({
    queryKey: ['products', 'flash-sale'],
    queryFn: () => api.getProducts({ is_flash_sale: true, sort: 'discount' }),
  });

  const { data: saleProducts = [], isLoading: saleLoading } = useQuery({
    queryKey: ['products', 'on-sale'],
    queryFn: () => api.getProducts({ on_sale: true, sort: 'discount' }),
  });

  const handleCopyPromo = async () => {
    try {
      await navigator.clipboard.writeText('YELKA10');
    } catch {
      // Clipboard fallback ignored
    }
    setCopied(true);
    showToast(t.promos.promoCopied, 'success');
    window.setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-10 px-4 py-8 sm:px-6 lg:px-8">
      {/* Amber Promo Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-amber-300 bg-gradient-to-br from-brand-amber via-amber-400 to-orange-400 px-6 py-10 text-brand-ink shadow-card sm:px-10 sm:py-12">
        <div
          className="pointer-events-none absolute -right-12 -top-12 h-56 w-56 rounded-full bg-white/30 blur-2xl"
          aria-hidden="true"
        />
        <div className="relative grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <Badge
              variant="dark"
              icon={<Flame className="h-3.5 w-3.5 text-brand-amber" />}
              className="mb-4"
            >
              {t.promos.badge}
            </Badge>
            <h1 className="font-display text-3xl font-extrabold leading-tight sm:text-4xl lg:text-5xl">
              {t.promos.title}
            </h1>
            <p className="mt-3 max-w-xl text-sm font-medium leading-relaxed text-amber-950 sm:text-base">
              {t.promos.subtitle}
            </p>

            <button
              type="button"
              onClick={() => void handleCopyPromo()}
              className="mt-6 inline-flex min-h-[48px] items-center gap-3 rounded-2xl border-2 border-dashed border-brand-ink/40 bg-white/90 px-5 text-sm font-bold text-brand-ink shadow-sm transition-all hover:bg-white"
            >
              <Tag className="h-4 w-4 text-brand-green" />
              <span>{t.promos.promoHintLabel}</span>
              <span className="font-mono text-base font-extrabold tracking-widest">YELKA10</span>
              {copied ? (
                <Check className="h-4 w-4 text-brand-green" />
              ) : (
                <Copy className="h-4 w-4 text-slate-500" />
              )}
            </button>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-2xl bg-brand-ink/95 p-5 text-white shadow-floating">
              <p className="text-center text-xs font-semibold uppercase tracking-wider text-amber-300">
                {t.promos.countdownLabel}
              </p>
              <div className="mt-4 grid grid-cols-4 gap-2 text-center">
                {[
                  { value: countdown.days, label: t.promos.days },
                  { value: countdown.hours, label: t.promos.hours },
                  { value: countdown.mins, label: t.promos.mins },
                  { value: countdown.secs, label: t.promos.secs },
                ].map((unit) => (
                  <div key={unit.label} className="rounded-xl bg-slate-800/90 py-3">
                    <p className="font-display text-2xl font-extrabold tabular-nums sm:text-3xl">
                      {String(unit.value).padStart(2, '0')}
                    </p>
                    <p className="mt-0.5 text-[11px] font-medium text-slate-300">{unit.label}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Ready-made combos (Tayyor to'plamlar) */}
      <BundlesSection />

      {/* Dark Flash Sale Section */}
      <section className="rounded-3xl bg-brand-ink p-5 text-white shadow-card sm:p-8">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-amber text-brand-ink">
              <Zap className="h-6 w-6 fill-brand-ink" />
            </span>
            <div>
              <h2 className="font-display text-2xl font-extrabold">{t.promos.flashTitle}</h2>
              <p className="text-sm text-slate-300">{t.promos.flashSubtitle}</p>
            </div>
          </div>
          <Badge variant="discount">{flashProducts.length} {t.common.itemsCount}</Badge>
        </div>

        {flashLoading ? (
          <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <ProductCardSkeleton key={i} />
            ))}
          </div>
        ) : flashProducts.length === 0 ? (
          <p className="rounded-2xl border border-slate-700 bg-slate-900/60 p-8 text-center text-sm text-slate-300">
            {t.promos.emptyFlash}
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
            {flashProducts.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                onSelect={(p) => setSelectedProduct(p)}
              />
            ))}
          </div>
        )}
      </section>

      {/* Discounted Products Grid */}
      <section>
        <div className="mb-5 flex items-center justify-between gap-3">
          <h2 className="font-display text-2xl font-extrabold text-brand-ink">
            {t.promos.discountedTitle}
          </h2>
          <Badge variant="warning">{saleProducts.length} {t.common.itemsCount}</Badge>
        </div>

        {saleLoading ? (
          <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <ProductCardSkeleton key={i} />
            ))}
          </div>
        ) : saleProducts.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-brand-body">
            {t.promos.emptyDiscount}
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
            {saleProducts.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                onSelect={(p) => setSelectedProduct(p)}
              />
            ))}
          </div>
        )}
      </section>

      <ProductDetailModal
        product={selectedProduct}
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
      />
    </div>
  );
};
