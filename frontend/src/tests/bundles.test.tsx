import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import type { Bundle } from '../types';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { CartProvider, useCart } from '../lib/cart';
import { BundlesSection } from '../components/domain/BundlesSection';
import { api } from '../lib/api';

const SAMPLE_BUNDLES: Bundle[] = [
  {
    id: 1,
    title_uz: "Nonushta to'plami",
    title_ru: 'Набор Завтрак',
    desc_uz: 'Sut, tuxum va non',
    desc_ru: 'Молоко, яйца и хлеб',
    image: null,
    bundle_price: 37000,
    sort_order: 1,
    is_active: true,
    original_total: 41500,
    savings_amount: 4500,
    is_available: true,
    items: [
      {
        product_id: 10,
        slug: 'musaffo-sut-1l',
        name_uz: 'Sut 1L',
        name_ru: 'Молоко 1л',
        unit: 'dona',
        price: 12500,
        image: null,
        quantity: 1,
        available_stock: 20,
        line_total: 12500,
      },
      {
        product_id: 11,
        slug: 'tuxum-oq-10-dona',
        name_uz: 'Tuxum 10 dona',
        name_ru: 'Яйца 10 шт',
        unit: 'dona',
        price: 18000,
        image: null,
        quantity: 1,
        available_stock: 24,
        line_total: 18000,
      },
      {
        product_id: 12,
        slug: 'samarqand-non-issiq',
        name_uz: 'Non',
        name_ru: 'Лепёшка',
        unit: 'dona',
        price: 5500,
        image: null,
        quantity: 2,
        available_stock: 30,
        line_total: 11000,
      },
    ],
  },
  {
    id: 2,
    title_uz: "Osh to'plami",
    title_ru: 'Набор Плов',
    desc_uz: 'Guruch, yog, pomidor',
    desc_ru: 'Рис, масло, помидоры',
    image: null,
    bundle_price: 75000,
    sort_order: 2,
    is_active: true,
    original_total: 83500,
    savings_amount: 8500,
    is_available: false,
    items: [],
  },
];

const CartProbe: React.FC = () => {
  const { itemsCount } = useCart();
  return <div data-testid="cart-count">{itemsCount}</div>;
};

function renderSection() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <ToastProvider>
          <CartProvider>
            <MemoryRouter>
              <BundlesSection />
              <CartProbe />
            </MemoryRouter>
          </CartProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('BundlesSection (Tayyor to\'plamlar)', () => {
  it('adds all bundle items to the cart in one tap and shows total savings', async () => {
    vi.spyOn(api, 'getBundles').mockResolvedValue(SAMPLE_BUNDLES);
    const user = userEvent.setup();
    renderSection();

    await waitFor(() => expect(screen.getByText("Nonushta to'plami")).toBeInTheDocument());
    expect(screen.getByTestId('cart-count')).toHaveTextContent('0');

    await user.click(screen.getByTestId('bundle-add-1'));

    // 1 sut + 1 tuxum + 2 non = 4 items
    await waitFor(() => expect(screen.getByTestId('cart-count')).toHaveTextContent('4'));
    expect(screen.getByText(/Tejang: 4 500 so'm/)).toBeInTheDocument();
  });

  it('disables the add button for an unavailable bundle', async () => {
    vi.spyOn(api, 'getBundles').mockResolvedValue(SAMPLE_BUNDLES);
    renderSection();

    await waitFor(() => expect(screen.getByText("Osh to'plami")).toBeInTheDocument());
    expect(screen.getByTestId('bundle-add-2')).toBeDisabled();
  });
});
