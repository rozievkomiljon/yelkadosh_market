import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import type { Banner } from '../types';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { CartProvider, useCart } from '../lib/cart';
import { HeroBannerCarousel } from '../components/domain/HeroBannerCarousel';
import { QuickTilesStrip } from '../components/domain/QuickTilesStrip';
import { CartDrawer } from '../components/domain/CartDrawer';
import { BannersTab } from '../components/admin/BannersTab';
import { api } from '../lib/api';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: { id: 1, phone: '+998901112233', full_name: 'Owner', role: 'owner', cashback_balance: 0 },
    isAuthenticated: true,
    isStaff: true,
    isOwner: true,
    isLoading: false,
    openAuthModal: vi.fn(),
    refreshMe: vi.fn(),
  }),
}));

const SAMPLE_BANNERS: Banner[] = [
  {
    id: 1,
    title_uz: 'Click & Collect 20 daq',
    title_ru: 'Click & Collect за 20 мин',
    subtitle_uz: 'Navbatsiz olib keting',
    subtitle_ru: 'Без очереди',
    cta_text_uz: "Katalogga o'tish",
    cta_text_ru: 'В каталог',
    cta_url: '/catalog',
    desktop_image: '/static/catalog/banners/click-collect-20min.svg',
    mobile_image: '/static/catalog/banners/click-collect-20min.svg',
    bg_color: '#ECFDF5',
    sort_order: 1,
    starts_at: null,
    ends_at: null,
    is_active: true,
  },
  {
    id: 2,
    title_uz: 'Haftalik -30% Tezkor sotuv',
    title_ru: 'Скидка -30%',
    subtitle_uz: 'YELKA10 bilan yana -10%',
    subtitle_ru: 'Ещё -10%',
    cta_text_uz: 'Ko‘rish',
    cta_text_ru: 'Смотреть',
    cta_url: '/catalog?is_flash_sale=true',
    desktop_image: '/static/catalog/banners/haftalik-tezkor-sotuv.svg',
    mobile_image: '/static/catalog/banners/haftalik-tezkor-sotuv.svg',
    bg_color: '#FEF3C7',
    sort_order: 2,
    starts_at: null,
    ends_at: null,
    is_active: true,
  },
  {
    id: 3,
    title_uz: '3% Keshbek',
    title_ru: '3% Кешбэк',
    subtitle_uz: 'Har xaridda bonus',
    subtitle_ru: 'Бонус с каждой покупки',
    cta_text_uz: 'Batafsil',
    cta_text_ru: 'Подробнее',
    cta_url: '/promos',
    desktop_image: '/static/catalog/banners/keshbek-3-foiz.svg',
    mobile_image: '/static/catalog/banners/keshbek-3-foiz.svg',
    bg_color: '#0F172A',
    sort_order: 3,
    starts_at: null,
    ends_at: null,
    is_active: true,
  },
];

describe('HeroBannerCarousel & QuickTilesStrip', () => {
  it('renders slides with fetchpriority="high" on slide 1 and loading="lazy" on others, and supports arrows/dots/hover pause', async () => {
    const user = userEvent.setup();
    render(
      <I18nProvider>
        <MemoryRouter>
          <HeroBannerCarousel banners={SAMPLE_BANNERS} autoPlayMs={0} />
        </MemoryRouter>
      </I18nProvider>,
    );

    const carousel = screen.getByTestId('hero-banner-carousel');
    expect(carousel).toBeInTheDocument();

    const imgs = screen.getAllByRole('img', { hidden: true });
    expect(imgs).toHaveLength(3);
    expect(imgs[0]).toHaveAttribute('fetchpriority', 'high');
    expect(imgs[1]).toHaveAttribute('loading', 'lazy');
    expect(imgs[2]).toHaveAttribute('loading', 'lazy');

    // Next arrow moves to slide 2
    await user.click(screen.getByTestId('carousel-next'));
    expect(screen.getByTestId('carousel-track')).toHaveStyle({ transform: 'translateX(-100%)' });

    // Dot 3 jumps to slide 3
    await user.click(screen.getByTestId('carousel-dot-2'));
    expect(screen.getByTestId('carousel-track')).toHaveStyle({ transform: 'translateX(-200%)' });

    // Pause on hover
    fireEvent.mouseEnter(carousel);
    expect(carousel).toHaveAttribute('data-paused', 'true');
    fireEvent.mouseLeave(carousel);
    expect(carousel).toHaveAttribute('data-paused', 'false');
  });

  it('renders all 6 Uzum-style Quick Tiles with expected labels and routes', () => {
    render(
      <I18nProvider>
        <MemoryRouter>
          <QuickTilesStrip />
        </MemoryRouter>
      </I18nProvider>,
    );

    expect(screen.getByTestId('quick-tiles-strip')).toBeInTheDocument();
    expect(screen.getByTestId('quick-tile-flash-sale')).toHaveTextContent('Tezkor sotuv');
    expect(screen.getByTestId('quick-tile-flash-sale')).toHaveAttribute(
      'href',
      '/catalog?is_flash_sale=true',
    );
    expect(screen.getByTestId('quick-tile-weekly-hit')).toHaveTextContent('Haftalik hit');
    expect(screen.getByTestId('quick-tile-breakfast')).toHaveTextContent('Nonushta');
    expect(screen.getByTestId('quick-tile-new-arrivals')).toHaveTextContent('Yangi kelgan');
    expect(screen.getByTestId('quick-tile-cashback')).toHaveTextContent('3% Keshbek');
    expect(screen.getByTestId('quick-tile-express')).toHaveTextContent('20 daq tayyor');
  });

  it('shows CartDrawer promo progress bar and smart category-based upsell chips', async () => {
    vi.spyOn(api, 'getPickupSlots').mockResolvedValue([]);
    vi.spyOn(api, 'getProducts').mockResolvedValue([
      {
        id: 201,
        slug: 'sut-1l',
        name_uz: 'Sut 1L',
        name_ru: 'Молоко 1л',
        category_slug: 'sut-mahsulotlari',
        category_name_uz: 'Sut mahsulotlari',
        category_name_ru: 'Молочные продукты',
        price: 12000,
        stock: 10,
      },
      {
        id: 202,
        slug: 'tandir-non',
        name_uz: 'Tandir non',
        name_ru: 'Лепёшка',
        category_slug: 'non-pishiriq',
        category_name_uz: 'Non va pishiriqlar',
        category_name_ru: 'Хлеб и выпечка',
        price: 5500,
        stock: 10,
      },
    ]);

    const SeedCart: React.FC = () => {
      const { addItem, openCart } = useCart();
      return (
        <button
          type="button"
          onClick={() => {
            addItem(
              {
                id: 1,
                slug: 'pomidor',
                name_uz: 'Pomidor',
                name_ru: 'Помидор',
                category_slug: 'sabzavot-meva',
                price: 20000,
                stock: 5,
              },
              2,
            );
            openCart();
          }}
        >
          open-seeded
        </button>
      );
    };

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <CartProvider>
              <MemoryRouter>
                <SeedCart />
                <CartDrawer />
              </MemoryRouter>
            </CartProvider>
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await user.click(screen.getByText('open-seeded'));
    await waitFor(() => expect(screen.getByTestId('cart-promo-progress')).toBeInTheDocument());
    expect(screen.getByTestId('cart-promo-progress')).toHaveTextContent('40%');
    expect(screen.getByTestId('cart-promo-progress')).toHaveTextContent('YELKA10');

    await waitFor(() => expect(screen.getByTestId('cart-upsell-section')).toBeInTheDocument());
    expect(screen.getByRole('button', { name: 'Sut mahsulotlari' })).toBeInTheDocument();
  });

  it('renders Admin BannersTab and opens live-preview creation modal', async () => {
    vi.spyOn(api, 'getAdminBanners').mockResolvedValue(SAMPLE_BANNERS);
    const updateSpy = vi.spyOn(api, 'updateBanner').mockResolvedValue({
      ...SAMPLE_BANNERS[0],
      is_active: false,
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <BannersTab />
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByText('Click & Collect 20 daq')).toBeInTheDocument());
    await user.click(screen.getByTestId('toggle-banner-1'));
    expect(updateSpy).toHaveBeenCalledWith(1, { is_active: false });

    await user.click(screen.getByRole('button', { name: /Yangi banner/i }));
    expect(screen.getByTestId('banner-live-preview')).toBeInTheDocument();
  });
});
