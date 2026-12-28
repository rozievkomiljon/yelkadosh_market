import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { CartProvider, useCart } from '../lib/cart';
import { WeeklyCartStrip } from '../components/domain/WeeklyCartStrip';
import { api } from '../lib/api';
import type { Product } from '../types';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: { id: 3, phone: '+998903334455', full_name: 'Ali', role: 'customer', cashback_balance: 0 },
    isAuthenticated: true,
    isStaff: false,
    isOwner: false,
    isLoading: false,
    openAuthModal: vi.fn(),
  }),
}));

const PRODUCTS: Product[] = [
  { id: 1, slug: 'sut', name_uz: 'Sut 1L', name_ru: 'Молоко', price: 12500, stock: 20 },
  { id: 2, slug: 'non', name_uz: 'Non', name_ru: 'Лепёшка', price: 5500, stock: 30 },
];

const CartProbe: React.FC = () => {
  const { itemsCount } = useCart();
  return <div data-testid="cart-count">{itemsCount}</div>;
};

describe('WeeklyCartStrip (Haftalik savatim)', () => {
  it('renders top items and adds all to the cart in one tap', async () => {
    vi.spyOn(api, 'getTopItems').mockResolvedValue({
      count: 2,
      is_fallback: false,
      results: PRODUCTS,
    });
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <CartProvider>
              <MemoryRouter>
                <WeeklyCartStrip />
                <CartProbe />
              </MemoryRouter>
            </CartProvider>
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByText('Sut 1L')).toBeInTheDocument());
    expect(screen.getByText('Tez qayta band qilish')).toBeInTheDocument();
    expect(screen.getByTestId('cart-count')).toHaveTextContent('0');

    await user.click(screen.getByTestId('weekly-cart-add-all'));
    await waitFor(() => expect(screen.getByTestId('cart-count')).toHaveTextContent('2'));
  });
});
