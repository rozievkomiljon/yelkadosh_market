import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { CartProvider, useCart } from '../lib/cart';
import { CartDrawer } from '../components/domain/CartDrawer';
import { StickyMobileCartBar } from '../components/domain/StickyMobileCartBar';
import { formatUzPhoneInput, getPickupCountdown } from '../lib/format';
import { api } from '../lib/api';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: null,
    isAuthenticated: false,
    isStaff: false,
    isOwner: false,
    isLoading: false,
    refreshMe: vi.fn(),
  }),
}));

const SeedCartAndOpen: React.FC = () => {
  const { addItem, openCart } = useCart();
  return (
    <button
      type="button"
      onClick={() => {
        addItem(
          {
            id: 101,
            slug: 'pomidor',
            name_uz: 'Pomidor',
            name_ru: 'Помидор',
            price: 16000,
            original_price: 20000,
            stock: 4,
            unit_label: 'kg',
          },
          2,
        );
        openCart();
      }}
    >
      seed-open
    </button>
  );
};

describe('Cash-at-pickup helpers & 2-stage CartDrawer', () => {
  it('computes pickup countdown and overdue states accurately', () => {
    const base = new Date(2026, 11, 27, 10, 0, 0).getTime();
    const soon = getPickupCountdown('2026-12-27', '10:25', 'uz', base);
    expect(soon?.label).toBe('25 daq qoldi');
    expect(soon?.urgency).toBe('warning');

    const overdue = getPickupCountdown('2026-12-27', '09:30', 'uz', base);
    expect(overdue?.label).toBe('Kechikmoqda');
    expect(overdue?.urgency).toBe('overdue');
  });

  it('formats Uzbek phone input mask cleanly', () => {
    expect(formatUzPhoneInput('901234567')).toBe('+998 90 123 45 67');
  });

  it('renders 2-stage CartDrawer with savings, quick notes, Bugun/Ertaga and NO Click/Payme when disabled', async () => {
    vi.spyOn(api, 'getPickupSlots').mockResolvedValue([
      {
        id: 1,
        code: 'express',
        label_uz: 'Tezkor 20–30 daq',
        label_ru: 'Экспресс 20–30 мин',
        start_time: '08:00',
        end_time: '23:00',
        is_express: true,
        max_orders: 10,
        current_orders: 7,
        is_available: true,
      },
    ]);
    vi.spyOn(api, 'getProducts').mockResolvedValue([]);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();

    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <CartProvider>
              <MemoryRouter initialEntries={['/catalog']}>
                <SeedCartAndOpen />
                <StickyMobileCartBar />
                <CartDrawer />
              </MemoryRouter>
            </CartProvider>
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await user.click(screen.getByText('seed-open'));

    // Sticky mobile bar appears when cart > 0
    expect(screen.getByTestId('sticky-mobile-cart-bar')).toBeInTheDocument();

    // Stage 1: Savings banner (4,000 * 2 = 8,000 so'm)
    await waitFor(() => expect(screen.getByTestId('cart-savings-banner')).toBeInTheDocument());
    expect(screen.getByTestId('cart-savings-banner')).toHaveTextContent("8 000 so'm");

    // Advance to Stage 2
    await user.click(screen.getByRole('button', { name: /Davom etish: Vaqt tanlash/i }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Bugun' })).toBeInTheDocument());
    expect(screen.getByRole('button', { name: 'Ertaga' })).toBeInTheDocument();
    expect(screen.getByText(/3 joy qoldi/)).toBeInTheDocument();

    // Payment pills: Naqd / Karta / Nasiya — NO Click / Payme
    expect(screen.getByRole('button', { name: 'Naqd' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Karta' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Nasiya' })).toBeInTheDocument();
    expect(screen.queryByText(/Click/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Payme/i)).not.toBeInTheDocument();

    // Quick-note chips
    const chip = screen.getByRole('button', { name: /\+ Kesilgan non/i });
    await user.click(chip);
    expect(screen.getByLabelText(/Izoh/i)).toHaveValue('Kesilgan non');
  });
});
