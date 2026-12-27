import React from 'react';
import { Link } from 'react-router-dom';
import {
  Clock,
  Coffee,
  Flame,
  Percent,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { useI18n } from '../../i18n';

interface QuickTile {
  key: string;
  to: string;
  label: string;
  icon: React.ReactNode;
  bgClass: string;
  iconClass: string;
}

export const QuickTilesStrip: React.FC = () => {
  const { t } = useI18n();

  const tiles: QuickTile[] = [
    {
      key: 'flash-sale',
      to: '/catalog?is_flash_sale=true',
      label: t.banners.tileFlashSale,
      icon: <Flame className="h-5 w-5" />,
      bgClass: 'bg-rose-50 border-rose-200/80 hover:border-rose-300',
      iconClass: 'bg-rose-500 text-white',
    },
    {
      key: 'weekly-hit',
      to: '/catalog?sort=popular',
      label: t.banners.tileWeeklyHit,
      icon: <TrendingUp className="h-5 w-5" />,
      bgClass: 'bg-amber-50 border-amber-200/80 hover:border-amber-300',
      iconClass: 'bg-brand-amber text-white',
    },
    {
      key: 'breakfast',
      to: '/catalog?category=sut-mahsulotlari',
      label: t.banners.tileBreakfast,
      icon: <Coffee className="h-5 w-5" />,
      bgClass: 'bg-sky-50 border-sky-200/80 hover:border-sky-300',
      iconClass: 'bg-sky-600 text-white',
    },
    {
      key: 'new-arrivals',
      to: '/catalog?sort=newest',
      label: t.banners.tileNewArrivals,
      icon: <Sparkles className="h-5 w-5" />,
      bgClass: 'bg-violet-50 border-violet-200/80 hover:border-violet-300',
      iconClass: 'bg-violet-600 text-white',
    },
    {
      key: 'cashback',
      to: '/promos',
      label: t.banners.tileCashback,
      icon: <Percent className="h-5 w-5" />,
      bgClass: 'bg-emerald-50 border-emerald-200/80 hover:border-emerald-300',
      iconClass: 'bg-brand-green text-white',
    },
    {
      key: 'express',
      to: '/catalog?in_stock=true',
      label: t.banners.tileExpress,
      icon: <Clock className="h-5 w-5" />,
      bgClass: 'bg-slate-100 border-slate-200 hover:border-slate-300',
      iconClass: 'bg-brand-ink text-white',
    },
  ];

  return (
    <section
      className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8"
      aria-label={t.home.categoriesTitle}
      data-testid="quick-tiles-strip"
    >
      <div className="no-scrollbar flex gap-2.5 overflow-x-auto pb-1 lg:grid lg:grid-cols-6 lg:gap-3 lg:overflow-visible">
        {tiles.map((tile) => (
          <Link
            key={tile.key}
            to={tile.to}
            data-testid={`quick-tile-${tile.key}`}
            className={`group flex min-w-[132px] shrink-0 items-center gap-2.5 rounded-2xl border px-3 py-3 transition-all hover:-translate-y-0.5 hover:shadow-sm lg:min-w-0 ${tile.bgClass}`}
          >
            <span
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl shadow-sm transition-transform group-hover:scale-105 ${tile.iconClass}`}
            >
              {tile.icon}
            </span>
            <span className="text-xs font-bold leading-snug text-brand-ink sm:text-[13px]">
              {tile.label}
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
};
