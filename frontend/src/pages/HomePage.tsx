import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRight,
  BellRing,
  CheckCircle2,
  Clock,
  Flame,
  PackageCheck,
  QrCode,
  Send,
  ShoppingBag,
  Sparkles,
} from 'lucide-react';
import type { Product } from '../types';
import { api } from '../lib/api';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { Badge, Button, ProductCardSkeleton } from '../components/ui';
import {
  BundlesSection,
  HeroBannerCarousel,
  ProductCard,
  ProductDetailModal,
  QuickTilesStrip,
  WeeklyCartStrip,
} from '../components/domain';

export const HomePage: React.FC = () => {
  const { t, pick } = useI18n();
  usePageMeta(`${t.seo.homeTitle} — ${t.brand.name}`, t.seo.homeDescription);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const botUsername = import.meta.env.VITE_BOT_USERNAME || 'yelkadosh_market_bot';

  const { data: banners = [], isLoading: bannersLoading } = useQuery({
    queryKey: ['banners'],
    queryFn: () => api.getBanners(),
    staleTime: 60_000,
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.getCategories(),
    staleTime: 60_000,
  });

  const { data: products = [], isLoading: productsLoading } = useQuery({
    queryKey: ['products', 'home-deals'],
    queryFn: () => api.getProducts({ sort: 'discount' }),
    staleTime: 30_000,
  });

  const featuredDeals = products.slice(0, 8);
  const showDynamicHero = bannersLoading || banners.length > 0;

  return (
    <div className="space-y-8 pb-8 sm:space-y-12">
      {/* Dynamic Hero Banner Carousel + Quick Tiles Strip */}
      {showDynamicHero ? (
        <div className="space-y-4 sm:space-y-5">
          <HeroBannerCarousel banners={banners} isLoading={bannersLoading} />
          <QuickTilesStrip />
        </div>
      ) : (
        <div className="space-y-5">
          <section className="relative overflow-hidden border-b border-brand-border bg-gradient-to-br from-emerald-50/90 via-white to-amber-50/50">
        <div
          className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-emerald-200/35 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-24 left-10 h-72 w-72 rounded-full bg-amber-200/30 blur-3xl"
          aria-hidden="true"
        />

        <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-12 lg:px-8 lg:py-20">
          <div className="lg:col-span-7">
            <Badge
              variant="success"
              icon={<Sparkles className="h-3.5 w-3.5" />}
              className="mb-4 px-3.5 py-1.5 text-xs"
            >
              {t.home.heroBadge}
            </Badge>

            <h1 className="font-display text-3xl font-extrabold leading-[1.12] text-brand-ink sm:text-5xl lg:text-[52px]">
              {t.home.heroTitle}
            </h1>

            <p className="mt-4 max-w-xl text-base leading-relaxed text-brand-body sm:text-lg">
              {t.home.heroSubtitle}
            </p>

            <div className="mt-7 flex flex-wrap gap-3">
              <Link to="/catalog">
                <Button size="lg" rightIcon={<ArrowRight className="h-5 w-5" />}>
                  {t.home.heroCtaCatalog}
                </Button>
              </Link>
              <Link to="/promos">
                <Button size="lg" variant="amber" leftIcon={<Flame className="h-5 w-5" />}>
                  {t.home.heroCtaPromos}
                </Button>
              </Link>
            </div>

            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2.5 text-sm font-medium text-brand-body">
              <span className="inline-flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-brand-green" />
                {t.home.heroTrustFresh}
              </span>
              <span className="inline-flex items-center gap-2">
                <Clock className="h-4 w-4 text-brand-green" />
                {t.home.heroTrustFast}
              </span>
              <span className="inline-flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-brand-amber" />
                {t.home.heroTrustCashback}
              </span>
            </div>
          </div>

          {/* Floating live pickup card */}
          <div className="lg:col-span-5">
            <div className="mx-auto max-w-sm rounded-3xl border border-emerald-200/80 bg-white p-6 shadow-floating">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-green text-white shadow-sm">
                    <PackageCheck className="h-6 w-6" />
                  </span>
                  <div>
                    <p className="font-mono text-lg font-extrabold text-brand-ink tabular-nums">
                      {t.home.heroCardCode}
                    </p>
                    <p className="text-xs font-medium text-brand-body">{t.home.heroCardSlot}</p>
                  </div>
                </div>
                <span className="relative flex h-3 w-3" aria-hidden="true">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-brand-green opacity-75" />
                  <span className="relative inline-flex h-3 w-3 rounded-full bg-brand-green" />
                </span>
              </div>

              <div className="mt-5 rounded-2xl border border-emerald-200 bg-brand-green-soft p-4">
                <div className="flex items-center justify-between">
                  <Badge variant="success">{t.home.heroCardStatus}</Badge>
                  <QrCode className="h-5 w-5 text-brand-green-hover" />
                </div>
                <p className="mt-3 text-sm font-semibold text-brand-ink tabular-nums">
                  {t.home.heroCardItems}
                </p>
                <div className="mt-3 grid grid-cols-4 gap-1.5">
                  <span className="h-1.5 rounded-full bg-brand-green" />
                  <span className="h-1.5 rounded-full bg-brand-green" />
                  <span className="h-1.5 rounded-full bg-brand-green" />
                  <span className="h-1.5 rounded-full bg-emerald-200" />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between text-xs font-medium text-brand-body">
                <span>{t.brand.address}</span>
                <span className="font-semibold text-brand-ink">{t.brand.instagram}</span>
              </div>
            </div>
          </div>
        </div>
      </section>
          <QuickTilesStrip />
        </div>
      )}

      {/* One-tap weekly reorder strip (authenticated customers) */}
      <WeeklyCartStrip />

      {/* How it works */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-6 text-center sm:mb-8">
          <h2 className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
            {t.home.howTitle}
          </h2>
          <p className="mt-1.5 text-sm text-brand-body sm:text-base">{t.home.howSubtitle}</p>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            {
              icon: <ShoppingBag className="h-6 w-6 text-brand-green" />,
              bg: 'bg-brand-green-soft border-emerald-200',
              title: t.home.step1Title,
              desc: t.home.step1Desc,
            },
            {
              icon: <Clock className="h-6 w-6 text-brand-amber" />,
              bg: 'bg-brand-amber-soft border-amber-200',
              title: t.home.step2Title,
              desc: t.home.step2Desc,
            },
            {
              icon: <QrCode className="h-6 w-6 text-brand-ink" />,
              bg: 'bg-slate-100 border-slate-200',
              title: t.home.step3Title,
              desc: t.home.step3Desc,
            },
          ].map((step) => (
            <div
              key={step.title}
              className="rounded-2xl border border-brand-border bg-white p-6 shadow-card"
            >
              <div
                className={`mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl border ${step.bg}`}
              >
                {step.icon}
              </div>
              <h3 className="font-display text-lg font-bold text-brand-ink">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-brand-body">{step.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Categories horizontal chips */}
      {categories.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-4 flex items-center justify-between gap-3">
            <h2 className="font-display text-xl font-extrabold text-brand-ink sm:text-2xl">
              {t.home.categoriesTitle}
            </h2>
            <Link
              to="/catalog"
              className="inline-flex min-h-[44px] items-center gap-1 text-sm font-semibold text-brand-green-hover hover:underline"
            >
              <span>{t.common.viewAll}</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="flex gap-2.5 overflow-x-auto pb-2 no-scrollbar">
            <Link
              to="/catalog"
              className="inline-flex min-h-[44px] shrink-0 items-center rounded-pill border border-brand-ink bg-brand-ink px-5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-slate-800"
            >
              {t.common.all}
            </Link>
            {categories.map((cat) => (
              <Link
                key={cat.id}
                to={`/catalog?category=${encodeURIComponent(cat.slug)}`}
                className="inline-flex min-h-[44px] shrink-0 items-center gap-2 rounded-pill border border-brand-border bg-white px-5 text-sm font-semibold text-brand-ink shadow-sm transition-all hover:border-brand-green hover:bg-brand-green-soft hover:text-brand-green-hover"
              >
                <span>{pick(cat.name_uz, cat.name_ru)}</span>
                {typeof cat.products_count === 'number' && cat.products_count > 0 && (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-600 tabular-nums">
                    {cat.products_count}
                  </span>
                )}
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Weekly hot deals */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
              {t.home.dealsTitle}
            </h2>
            <p className="mt-1 text-sm text-brand-body">{t.home.dealsSubtitle}</p>
          </div>
          <Link
            to="/promos"
            className="inline-flex min-h-[44px] items-center gap-1 text-sm font-semibold text-brand-green-hover hover:underline"
          >
            <span>{t.common.viewAll}</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
          {productsLoading
            ? Array.from({ length: 4 }).map((_, i) => <ProductCardSkeleton key={i} />)
            : featuredDeals.map((product) => (
                <ProductCard
                  key={product.id}
                  product={product}
                  onSelect={(p) => setSelectedProduct(p)}
                />
              ))}
        </div>
      </section>

      {/* Ready-made combos (Tayyor to'plamlar) */}
      <BundlesSection />

      {/* Dark Slate Telegram Automation Banner */}
      <section className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="relative overflow-hidden rounded-3xl bg-brand-ink px-6 py-10 text-white shadow-floating sm:px-10 sm:py-12">
          <div
            className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-brand-green/25 blur-3xl"
            aria-hidden="true"
          />
          <div
            className="pointer-events-none absolute -bottom-24 left-10 h-64 w-64 rounded-full bg-brand-amber/20 blur-3xl"
            aria-hidden="true"
          />

          <div className="relative grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <Badge
                variant="dark"
                icon={<BellRing className="h-3.5 w-3.5 text-brand-amber" />}
                className="mb-4 border-slate-700 bg-slate-800/90"
              >
                {t.home.tgBadge}
              </Badge>
              <h2 className="font-display text-2xl font-extrabold leading-tight sm:text-4xl">
                {t.home.tgTitle}
              </h2>
              <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-300 sm:text-base">
                {t.home.tgDesc}
              </p>
              <ul className="mt-5 space-y-2 text-sm text-slate-200">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                  <span>{t.home.tgFeature1}</span>
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                  <span>{t.home.tgFeature2}</span>
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                  <span>{t.home.tgFeature3}</span>
                </li>
              </ul>
            </div>

            <div className="flex flex-col items-start gap-4 lg:col-span-5 lg:items-end">
              <a
                href={`https://t.me/${botUsername.replace(/^@/, '')}`}
                target="_blank"
                rel="noreferrer"
                className="w-full sm:w-auto"
              >
                <Button
                  size="lg"
                  variant="amber"
                  fullWidth
                  leftIcon={<Send className="h-5 w-5" />}
                >
                  {t.home.tgCta}
                </Button>
              </a>
              <p className="font-mono text-xs text-slate-400">@{botUsername.replace(/^@/, '')}</p>
            </div>
          </div>
        </div>
      </section>

      <ProductDetailModal
        product={selectedProduct}
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
      />
    </div>
  );
};
