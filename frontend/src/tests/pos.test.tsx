import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { ThermalReceipt } from '../components/pos/ThermalReceipt';
import { PosPage } from '../pages/PosPage';
import { api } from '../lib/api';
import type { PosSale } from '../types';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: { id: 2, phone: '+998902223344', full_name: 'Aziza', role: 'staff', cashback_balance: 0 },
    isAuthenticated: true,
    isStaff: true,
    isOwner: false,
    isLoading: false,
    openAuthModal: vi.fn(),
  }),
}));

describe('POS & ThermalReceipt', () => {
  it('renders 80mm thermal receipt with store name, code, items, and change', () => {
    const sale: PosSale = {
      id: 1,
      code: '#POS-1001',
      shift: 1,
      cashier: 2,
      cashier_name: 'Aziza',
      status: 'completed',
      payment_method: 'cash',
      subtotal: 40000,
      discount_percent: 10,
      discount_amount: 4000,
      total: 36000,
      tendered_total: 50000,
      change_amount: 14000,
      created_at: '2026-12-27T10:00:00Z',
      items: [
        {
          id: 1,
          product_name_uz: 'Pomidor',
          product_name_ru: 'Помидор',
          unit_price: 20000,
          quantity: 2,
          line_total: 40000,
        },
      ],
      payments: [{ method: 'cash', amount: 36000, tendered_amount: 50000, change_amount: 14000 }],
    };

    render(
      <I18nProvider>
        <ThermalReceipt sale={sale} widthMm={80} />
      </I18nProvider>,
    );

    expect(screen.getByText('YELKADOSH MARKET')).toBeInTheDocument();
    expect(screen.getByText('#POS-1001')).toBeInTheDocument();
    expect(screen.getByText('Pomidor')).toBeInTheDocument();
    expect(screen.getByText('Aziza')).toBeInTheDocument();
    expect(screen.getByText(/14 000 so'm/)).toBeInTheDocument();
  });

  it('adds scanned barcode product and opens payment modal with live change calculation', async () => {
    vi.spyOn(api, 'getCurrentShift').mockResolvedValue({
      shift: {
        id: 10,
        cashier: 2,
        cashier_name: 'Aziza',
        status: 'open',
        opening_cash: 100000,
        expected_cash: 100000,
        actual_cash: null,
        discrepancy: 0,
        cash_sales_total: 0,
        card_sales_total: 0,
        nasiya_sales_total: 0,
        cash_repayments_total: 0,
        refunds_total: 0,
        cash_refunds_total: 0,
        sales_count: 0,
        opened_at: '2026-12-27T08:00:00Z',
        closed_at: null,
      },
    });
    vi.spyOn(api, 'lookupProductByBarcode').mockResolvedValue({
      id: 77,
      slug: 'sut-1l',
      name_uz: 'Musaffo sut',
      name_ru: 'Молоко',
      price: 15000,
      stock: 10,
      barcode: '4780000000771',
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const user = userEvent.setup();
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <MemoryRouter>
              <PosPage />
            </MemoryRouter>
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    const scanInput = await screen.findByTestId('pos-barcode-input');
    await user.type(scanInput, '4780000000771{Enter}');
    await waitFor(() => expect(screen.getByText('Musaffo sut')).toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: /F4/i }));
    await waitFor(() => expect(screen.getByTestId('pos-change')).toBeInTheDocument());
  });
});
