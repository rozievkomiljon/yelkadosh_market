import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { RotateCcw, Search, SlidersHorizontal, X } from 'lucide-react';
import type { Product, SortOption } from '../types';
import { api } from '../lib/api';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { useAuth } from '../lib/auth';
import { useToast } from '../lib/toast';
import { Button, ProductCardSkeleton } from '../components/ui';
import { ProductCard, ProductDetailModal, ProductRequestCard } from '../components/domain';

export const CatalogPage: React.FC = () => {
  const { t, pick } = useI18n();
  usePageMeta(`${t.seo.catalogTitle} — ${t.brand.name}`, t.seo.catalogDescription);
  const { isAuthenticated, openAuthModal } = useAuth();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const parseSortParam = (raw: string | null): SortOption => {
    if (
      raw === 'price_asc' ||
      raw === 'price_desc' ||
      raw === 'discount' ||
      raw === 'newest' ||
      raw === 'popular'
    ) {
      return raw;
    }
    return 'popular';
  };

  const initialCategory = searchParams.get('category') || '';
  const initialSearch = searchParams.get('search') || '';
  const initialOnSale = searchParams.get('on_sale') === 'true';
  const initialFlashSale = searchParams.get('is_flash_sale') === 'true';
  const initialInStock = searchParams.get('in_stock') === 'true';
  const initialSort = parseSortParam(searchParams.get('sort'));

  const [searchInput, setSearchInput] = useState(initialSearch);
  const [debouncedSearch, setDebouncedSearch] = useState(initialSearch);
  const [selectedCategory, setSelectedCategory] = useState(initialCategory);
  const [sort, setSort] = useState<SortOption>(initialSort);
  const [inStock, setInStock] = useState(initialInStock);
  const [onSale, setOnSale] = useState(initialOnSale);
  const [isFlashSale, setIsFlashSale] = useState(initialFlashSale);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);

  useEffect(() => {
    const cat = searchParams.get('category') || '';
    const nextFlash = searchParams.get('is_flash_sale') === 'true';
    const nextOnSale = searchParams.get('on_sale') === 'true';
    const nextInStock = searchParams.get('in_stock') === 'true';
    const nextSort = parseSortParam(searchParams.get('sort'));
    setSelectedCategory(cat);
    if (searchParams.has('is_flash_sale')) setIsFlashSale(nextFlash);
    if (searchParams.has('on_sale')) setOnSale(nextOnSale);
    if (searchParams.has('in_stock')) setInStock(nextInStock);
    if (searchParams.has('sort')) setSort(nextSort);
  }, [searchParams]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => api.getCategories(),
    staleTime: 60_000,
  });

  const { data: products = [], isLoading, isFetching } = useQuery({
    queryKey: ['products', { debouncedSearch, selectedCategory, sort, inStock, onSale, isFlashSale }],
    queryFn: () =>
      api.getProducts({
        search: debouncedSearch || undefined,
        category: selectedCategory || undefined,
        in_stock: inStock || undefined,
        on_sale: onSale || undefined,
        is_flash_sale: isFlashSale || undefined,
        sort,
      }),
  });

  const { data: favorites = [] } = useQuery({
    queryKey: ['favorites'],
    queryFn: () => api.getFavorites(),
    enabled: isAuthenticated,
  });

  const favoriteIds = new Set(favorites.map((f) => f.id));

  const favMutation = useMutation({
    mutationFn: async (product: Product) => {
      if (favoriteIds.has(product.id)) {
        await api.removeFavorite(product.id);
        return { added: false };
      }
      await api.addFavorite(product.id);
      return { added: true };
    },
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ['favorites'] });
      showToast(res.added ? t.product.favoriteAdd : t.product.favoriteRemove, 'success');
    },
    onError: () => showToast(t.common.errorGeneric, 'error'),
  });

  const handleCategoryChange = (slug: string) => {
    setSelectedCategory(slug);
    const next = new URLSearchParams(searchParams);
    if (slug) {
      next.set('category', slug);
    } else {
      next.delete('category');
    }
    setSearchParams(next, { replace: true });
  };

  const handleReset = () => {
    setSearchInput('');
    setDebouncedSearch('');
    handleCategoryChange('');
    setSort('popular');
    setInStock(false);
    setOnSale(false);
    setIsFlashSale(false);
  };

  const handleToggleFavorite = (product: Product) => {
    if (!isAuthenticated) {
      openAuthModal();
      return;
    }
    favMutation.mutate(product);
  };

  const hasFilters = Boolean(debouncedSearch || selectedCategory || inStock || onSale || isFlashSale);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="mb-6">
        <h1 className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
          {t.catalog.title}
        </h1>
        <p className="mt-1 text-sm text-brand-body">{t.catalog.subtitle}</p>
      </div>

      {/* Controls */}
      <div className="mb-6 space-y-4 rounded-2xl border border-brand-border bg-white p-4 shadow-card sm:p-5">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-8">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder={t.catalog.searchPlaceholder}
              className="min-h-[46px] w-full rounded-xl border border-brand-border bg-brand-surface pl-11 pr-10 text-sm text-brand-ink placeholder:text-slate-400 focus:border-brand-green focus:bg-white focus:outline-none"
            />
            {searchInput && (
              <button
                type="button"
                onClick={() => setSearchInput('')}
                aria-label={t.common.clear}
                className="absolute right-2 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-200 hover:text-brand-ink"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          <div className="md:col-span-4">
            <select
              aria-label={t.catalog.sortLabel}
              value={sort}
              onChange={(e) => setSort(e.target.value as SortOption)}
              className="min-h-[46px] w-full rounded-xl border border-brand-border bg-white px-3.5 text-sm font-semibold text-brand-ink focus:border-brand-green focus:outline-none"
            >
              <option value="popular">{t.catalog.sortPopular}</option>
              <option value="price_asc">{t.catalog.sortPriceAsc}</option>
              <option value="price_desc">{t.catalog.sortPriceDesc}</option>
              <option value="discount">{t.catalog.sortDiscount}</option>
              <option value="newest">{t.catalog.sortNewest}</option>
            </select>
          </div>
        </div>

        {/* Category pills */}
        <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
          <button
            type="button"
            onClick={() => handleCategoryChange('')}
            className={[
              'min-h-[44px] shrink-0 rounded-pill border px-4 text-sm font-semibold transition-colors',
              selectedCategory === ''
                ? 'border-brand-ink bg-brand-ink text-white'
                : 'border-brand-border bg-white text-brand-body hover:border-slate-300 hover:text-brand-ink',
            ].join(' ')}
          >
            {t.common.all}
          </button>
          {categories.map((cat) => {
            const active = selectedCategory === cat.slug;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => handleCategoryChange(cat.slug)}
                className={[
                  'min-h-[44px] shrink-0 rounded-pill border px-4 text-sm font-semibold transition-colors',
                  active
                    ? 'border-brand-green bg-brand-green text-white'
                    : 'border-brand-border bg-white text-brand-body hover:border-brand-green hover:text-brand-green-hover',
                ].join(' ')}
              >
                {pick(cat.name_uz, cat.name_ru)}
              </button>
            );
          })}
        </div>

        {/* Checkbox filters */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-brand-border pt-3">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-slate-500">
              <SlidersHorizontal className="h-3.5 w-3.5" />
              {t.catalog.filters}:
            </span>
            {[
              { checked: inStock, onChange: setInStock, label: t.catalog.filterInStock },
              { checked: onSale, onChange: setOnSale, label: t.catalog.filterOnSale },
              { checked: isFlashSale, onChange: setIsFlashSale, label: t.catalog.filterFlashSale },
            ].map((filter) => (
              <label
                key={filter.label}
                className="inline-flex min-h-[40px] cursor-pointer items-center gap-2 rounded-xl border border-brand-border bg-brand-surface px-3 text-sm font-medium text-brand-ink hover:border-slate-300"
              >
                <input
                  type="checkbox"
                  checked={filter.checked}
                  onChange={(e) => filter.onChange(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-brand-green focus:ring-brand-green"
                />
                <span>{filter.label}</span>
              </label>
            ))}
          </div>

          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-body tabular-nums">
              {isFetching && (
                <span className="h-2 w-2 rounded-full bg-brand-green animate-pulse" aria-hidden="true" />
              )}
              {isFetching ? t.common.loading : `${products.length} ${t.catalog.resultsCount}`}
            </span>
            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleReset}
                leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
              >
                {t.catalog.resetFilters}
              </Button>
            )}
          </div>
        </div>

        {/* Active filter chips */}
        {hasFilters && (
          <div className="flex flex-wrap gap-2 border-t border-brand-border pt-3">
            {debouncedSearch && (
              <button
                type="button"
                onClick={() => {
                  setSearchInput('');
                  setDebouncedSearch('');
                }}
                className="inline-flex min-h-[34px] items-center gap-1.5 rounded-pill border border-emerald-200 bg-brand-green-soft px-3 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
              >
                <span>«{debouncedSearch}»</span>
                <X className="h-3.5 w-3.5" />
              </button>
            )}
            {inStock && (
              <button
                type="button"
                onClick={() => setInStock(false)}
                className="inline-flex min-h-[34px] items-center gap-1.5 rounded-pill border border-emerald-200 bg-brand-green-soft px-3 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
              >
                <span>{t.catalog.filterInStock}</span>
                <X className="h-3.5 w-3.5" />
              </button>
            )}
            {onSale && (
              <button
                type="button"
                onClick={() => setOnSale(false)}
                className="inline-flex min-h-[34px] items-center gap-1.5 rounded-pill border border-amber-200 bg-brand-amber-soft px-3 text-xs font-semibold text-amber-900 hover:bg-amber-100"
              >
                <span>{t.catalog.filterOnSale}</span>
                <X className="h-3.5 w-3.5" />
              </button>
            )}
            {isFlashSale && (
              <button
                type="button"
                onClick={() => setIsFlashSale(false)}
                className="inline-flex min-h-[34px] items-center gap-1.5 rounded-pill border border-slate-700 bg-brand-ink px-3 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <span>{t.catalog.filterFlashSale}</span>
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Results grid */}
      {isLoading ? (
        <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <ProductCardSkeleton key={i} />
          ))}
        </div>
      ) : products.length === 0 ? (
        debouncedSearch ? (
          <div className="space-y-4">
            <ProductRequestCard initialQuery={debouncedSearch} />
            {hasFilters && (
              <div className="text-center">
                <Button
                  variant="ghost"
                  onClick={handleReset}
                  leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
                >
                  {t.catalog.resetFilters}
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-3xl border border-dashed border-slate-300 bg-white px-6 py-16 text-center">
            <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
              <Search className="h-7 w-7" />
            </div>
            <h2 className="font-display text-lg font-bold text-brand-ink">{t.catalog.emptyTitle}</h2>
            <p className="mt-1.5 text-sm text-brand-body">{t.catalog.emptyDesc}</p>
            {hasFilters && (
              <Button className="mt-5" variant="outline" onClick={handleReset}>
                {t.catalog.resetFilters}
              </Button>
            )}
          </div>
        )
      ) : (
        <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
          {products.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              isFavorite={favoriteIds.has(product.id) || Boolean(product.is_favorite)}
              onToggleFavorite={handleToggleFavorite}
              onSelect={(p) => setSelectedProduct(p)}
            />
          ))}
        </div>
      )}

      <ProductDetailModal
        product={selectedProduct}
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
        isFavorite={selectedProduct ? favoriteIds.has(selectedProduct.id) : false}
        onToggleFavorite={handleToggleFavorite}
      />
    </div>
  );
};
