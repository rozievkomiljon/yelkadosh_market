import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ChevronLeft, ChevronRight, Sparkles } from 'lucide-react';
import type { Banner } from '../../types';
import { useI18n } from '../../i18n';
import { Button } from '../ui';

export function isDarkHexColor(hex?: string | null): boolean {
  if (!hex) return false;
  const clean = hex.trim().replace('#', '');
  const full =
    clean.length === 3
      ? clean
          .split('')
          .map((c) => c + c)
          .join('')
      : clean;
  if (!/^[0-9a-fA-F]{6}$/.test(full)) return false;
  const r = parseInt(full.slice(0, 2), 16);
  const g = parseInt(full.slice(2, 4), 16);
  const b = parseInt(full.slice(4, 6), 16);
  const luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
  return luminance < 0.5;
}

interface HeroBannerCarouselProps {
  banners: Banner[];
  isLoading?: boolean;
  autoPlayMs?: number;
}

export const HeroBannerCarousel: React.FC<HeroBannerCarouselProps> = ({
  banners,
  isLoading = false,
  autoPlayMs = 5500,
}) => {
  const { t, pick } = useI18n();
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const touchStartX = useRef<number | null>(null);

  const count = banners.length;

  useEffect(() => {
    if (activeIndex >= count && count > 0) {
      setActiveIndex(0);
    }
  }, [activeIndex, count]);

  const goTo = useCallback(
    (index: number) => {
      if (count <= 0) return;
      setActiveIndex(((index % count) + count) % count);
    },
    [count],
  );

  const goNext = useCallback(() => goTo(activeIndex + 1), [activeIndex, goTo]);
  const goPrev = useCallback(() => goTo(activeIndex - 1), [activeIndex, goTo]);

  useEffect(() => {
    if (count <= 1 || isPaused || autoPlayMs <= 0) return;
    const timer = window.setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % count);
    }, autoPlayMs);
    return () => window.clearInterval(timer);
  }, [count, isPaused, autoPlayMs]);

  const handleTouchStart = (e: React.TouchEvent) => {
    touchStartX.current = e.touches[0]?.clientX ?? null;
    setIsPaused(true);
  };

  const handleTouchEnd = (e: React.TouchEvent) => {
    const startX = touchStartX.current;
    touchStartX.current = null;
    setIsPaused(false);
    if (startX === null || count <= 1) return;
    const endX = e.changedTouches[0]?.clientX ?? startX;
    const delta = endX - startX;
    if (delta > 40) {
      goPrev();
    } else if (delta < -40) {
      goNext();
    }
  };

  if (isLoading) {
    return (
      <section className="mx-auto max-w-7xl px-4 pt-4 sm:px-6 sm:pt-6 lg:px-8">
        <div className="h-[260px] w-full animate-pulse rounded-3xl bg-slate-200/80 sm:h-[340px]" />
      </section>
    );
  }

  if (count === 0) {
    return null;
  }

  return (
    <section
      className="mx-auto max-w-7xl px-4 pt-4 sm:px-6 sm:pt-6 lg:px-8"
      aria-roledescription="carousel"
      aria-label={t.banners.title}
      data-testid="hero-banner-carousel"
      data-paused={isPaused ? 'true' : 'false'}
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
      onFocus={() => setIsPaused(true)}
      onBlur={() => setIsPaused(false)}
    >
      <div
        className="relative overflow-hidden rounded-3xl border border-brand-border shadow-card"
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
      >
        <div
          className="flex transition-transform duration-500 ease-out"
          style={{ transform: `translateX(-${activeIndex * 100}%)` }}
          data-testid="carousel-track"
        >
          {banners.map((banner, idx) => {
            const isFirst = idx === 0;
            const dark = isDarkHexColor(banner.bg_color);
            const title = pick(banner.title_uz, banner.title_ru);
            const subtitle = pick(banner.subtitle_uz, banner.subtitle_ru);
            const ctaText = pick(banner.cta_text_uz, banner.cta_text_ru) || t.home.heroCtaCatalog;
            const ctaUrl = banner.cta_url || '/catalog';
            const isExternal = /^https?:\/\//i.test(ctaUrl);
            const desktopImg = banner.desktop_image || banner.mobile_image || '';
            const mobileImg = banner.mobile_image || banner.desktop_image || '';

            const imgPerfProps = isFirst
              ? ({ fetchpriority: 'high' } as React.ImgHTMLAttributes<HTMLImageElement>)
              : ({ loading: 'lazy' } as React.ImgHTMLAttributes<HTMLImageElement>);

            const ctaButton = (
              <Button
                size="lg"
                variant={dark ? 'amber' : 'primary'}
                rightIcon={<ArrowRight className="h-4 w-4" />}
                className="min-h-[46px]"
              >
                {ctaText}
              </Button>
            );

            return (
              <div
                key={banner.id}
                className="relative w-full shrink-0"
                style={{ backgroundColor: banner.bg_color || '#ECFDF5' }}
                role="group"
                aria-roledescription="slide"
                aria-label={`${idx + 1} / ${count}: ${title}`}
                aria-hidden={idx !== activeIndex}
                data-testid={`carousel-slide-${idx}`}
              >
                <div className="grid min-h-[260px] grid-cols-1 items-center gap-6 px-6 py-7 sm:min-h-[340px] sm:px-10 sm:py-10 md:grid-cols-12 lg:px-12">
                  <div className="z-10 md:col-span-7">
                    <span
                      className={`mb-3 inline-flex items-center gap-1.5 rounded-pill px-3 py-1 text-xs font-bold ${
                        dark
                          ? 'bg-white/15 text-emerald-200'
                          : 'bg-white/80 text-brand-green-hover'
                      }`}
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>{t.brand.name}</span>
                    </span>

                    {isFirst ? (
                      <h1
                        className={`font-display text-2xl font-extrabold leading-tight sm:text-4xl lg:text-[42px] ${
                          dark ? 'text-white' : 'text-brand-ink'
                        }`}
                      >
                        {title}
                      </h1>
                    ) : (
                      <h2
                        className={`font-display text-2xl font-extrabold leading-tight sm:text-4xl lg:text-[42px] ${
                          dark ? 'text-white' : 'text-brand-ink'
                        }`}
                      >
                        {title}
                      </h2>
                    )}

                    {subtitle && (
                      <p
                        className={`mt-2.5 max-w-xl text-sm leading-relaxed sm:mt-3 sm:text-base ${
                          dark ? 'text-slate-200' : 'text-brand-body'
                        }`}
                      >
                        {subtitle}
                      </p>
                    )}

                    <div className="mt-5 sm:mt-6">
                      {isExternal ? (
                        <a href={ctaUrl} target="_blank" rel="noreferrer">
                          {ctaButton}
                        </a>
                      ) : (
                        <Link to={ctaUrl}>{ctaButton}</Link>
                      )}
                    </div>
                  </div>

                  {desktopImg && (
                    <div className="flex justify-center md:col-span-5 md:justify-end">
                      <picture className="block w-full max-w-[360px] md:max-w-full">
                        {mobileImg && mobileImg !== desktopImg && (
                          <source media="(max-width: 639px)" srcSet={mobileImg} />
                        )}
                        <img
                          src={desktopImg}
                          alt={title}
                          decoding={isFirst ? 'sync' : 'async'}
                          className="h-[170px] w-full rounded-2xl object-cover shadow-md sm:h-[240px] lg:h-[260px]"
                          {...imgPerfProps}
                        />
                      </picture>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Navigation Arrows */}
        {count > 1 && (
          <>
            <button
              type="button"
              onClick={goPrev}
              aria-label={t.banners.prevSlide}
              data-testid="carousel-prev"
              className="absolute left-3 top-1/2 z-20 inline-flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-white/60 bg-white/85 text-brand-ink shadow-md backdrop-blur-sm transition hover:bg-white"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={goNext}
              aria-label={t.banners.nextSlide}
              data-testid="carousel-next"
              className="absolute right-3 top-1/2 z-20 inline-flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border border-white/60 bg-white/85 text-brand-ink shadow-md backdrop-blur-sm transition hover:bg-white"
            >
              <ChevronRight className="h-5 w-5" />
            </button>

            {/* Pagination Dots */}
            <div
              className="absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-2 rounded-pill bg-brand-ink/40 px-3 py-1.5 backdrop-blur-sm"
              role="tablist"
              aria-label={t.banners.title}
            >
              {banners.map((banner, idx) => {
                const active = idx === activeIndex;
                return (
                  <button
                    key={banner.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    aria-current={active ? 'true' : undefined}
                    aria-label={`${t.banners.goToSlide} ${idx + 1}`}
                    data-testid={`carousel-dot-${idx}`}
                    onClick={() => goTo(idx)}
                    className={`h-2.5 rounded-full transition-all ${
                      active ? 'w-6 bg-white' : 'w-2.5 bg-white/55 hover:bg-white/80'
                    }`}
                  />
                );
              })}
            </div>
          </>
        )}
      </div>
    </section>
  );
};
