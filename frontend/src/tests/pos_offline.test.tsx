import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { PosPage } from '../pages/PosPage';
import { api, ApiError } from '../lib/api';
import {
  enqueueSale,
  isNetworkError,
  loadQueue,
  syncQueue,
  type QueuedPosSale,
} from '../lib/posQueue';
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

const SHIFT = {
  id: 10,
  cashier: 2,
  cashier_name: 'Aziza',
  status: 'open' as const,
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
  opened_at: '2026-12-28T08:00:00Z',
  closed_at: null,
};

const SALE: PosSale = {
  id: 1,
  code: '#POS-2001',
  shift: 10,
  cashier: 2,
  cashier_name: 'Aziza',
  status: 'completed',
  payment_method: 'cash',
  subtotal: 15000,
  discount_percent: 0,
  discount_amount: 0,
  total: 15000,
  tendered_total: 15000,
  change_amount: 0,
  created_at: '2026-12-28T10:00:00Z',
  items: [
    {
      product_name_uz: 'Musaffo sut',
      product_name_ru: 'Молоко',
      unit_price: 15000,
      quantity: 1,
      line_total: 15000,
    },
  ],
  payments: [{ method: 'cash', amount: 15000, tendered_amount: 15000, change_amount: 0 }],
};

function makeQueued(id: string): QueuedPosSale {
  return {
    id,
    queuedAt: new Date().toISOString(),
    total: 15000,
    attempts: 0,
    payload: {
      items: [{ product_id: 77, quantity: 1 }],
      payments: [{ method: 'cash', amount: 15000, tendered_amount: 15000 }],
      discount_percent: 0,
    },
  };
}

beforeEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe('posQueue lib', () => {
  it('detects network errors vs API errors', () => {
    expect(isNetworkError(new TypeError('Failed to fetch'))).toBe(true);
    expect(isNetworkError(new ApiError('conflict', 409))).toBe(false);
  });

  it('persists and reloads the queue with idempotency keys', () => {
    enqueueSale(makeQueued('key-1'));
    enqueueSale(makeQueued('key-2'));
    const loaded = loadQueue();
    expect(loaded.map((s) => s.id)).toEqual(['key-1', 'key-2']);
  });

  it('sync removes sales on success and reuses the idempotency key', async () => {
    enqueueSale(makeQueued('key-1'));
    const spy = vi.spyOn(api, 'createPosSale').mockResolvedValue(SALE);
    const result = await syncQueue();
    expect(result.synced).toBe(1);
    expect(result.remaining).toHaveLength(0);
    expect(spy).toHaveBeenCalledWith(expect.any(Object), 'key-1');
    expect(loadQueue()).toHaveLength(0);
  });

  it('keeps the queue intact when still offline', async () => {
    enqueueSale(makeQueued('key-1'));
    enqueueSale(makeQueued('key-2'));
    vi.spyOn(api, 'createPosSale').mockRejectedValue(new TypeError('Failed to fetch'));
    const result = await syncQueue();
    expect(result.synced).toBe(0);
    expect(result.remaining.map((s) => s.id)).toEqual(['key-1', 'key-2']);
    expect(loadQueue()).toHaveLength(2);
  });

  it('keeps server-rejected sales for manual attention and continues', async () => {
    enqueueSale(makeQueued('key-bad'));
    enqueueSale(makeQueued('key-good'));
    vi.spyOn(api, 'createPosSale')
      .mockRejectedValueOnce(new ApiError('Zaxira yetarli emas', 409))
      .mockResolvedValueOnce(SALE);
    const result = await syncQueue();
    expect(result.synced).toBe(1);
    expect(result.failed).toHaveLength(1);
    expect(result.remaining.map((s) => s.id)).toEqual(['key-bad']);
    expect(result.remaining[0].lastError).toBe('Zaxira yetarli emas');
  });
});

describe('PosPage offline-resilient checkout', () => {
  function renderPos() {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    return render(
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
  }

  it('queues a sale on network failure, shows the amber badge, and syncs when back online', async () => {
    vi.spyOn(api, 'getCurrentShift').mockResolvedValue({ shift: SHIFT });
    vi.spyOn(api, 'lookupProductByBarcode').mockResolvedValue({
      id: 77,
      slug: 'sut-1l',
      name_uz: 'Musaffo sut',
      name_ru: 'Молоко',
      price: 15000,
      stock: 10,
      barcode: '4780000000771',
    });
    const saleSpy = vi
      .spyOn(api, 'createPosSale')
      .mockRejectedValue(new TypeError('Failed to fetch'));

    const user = userEvent.setup();
    renderPos();

    const scanInput = await screen.findByTestId('pos-barcode-input');
    await user.type(scanInput, '4780000000771{Enter}');
    await waitFor(() => expect(screen.getByText('Musaffo sut')).toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: /To‘lov \(F4\)/i }));
    await user.click(await screen.findByRole('button', { name: /Chekni yakunlash/i }));

    // Network failure -> sale queued, amber badge visible.
    await waitFor(() => expect(screen.getByTestId('pos-offline-badge')).toBeInTheDocument());
    expect(screen.getByTestId('pos-offline-badge')).toHaveTextContent('Oflayn navbat');
    expect(loadQueue()).toHaveLength(1);
    const queuedKey = loadQueue()[0].id;
    expect(saleSpy).toHaveBeenCalledWith(expect.any(Object), queuedKey);

    // Connectivity returns -> manual sync replays with the same idempotency key.
    saleSpy.mockResolvedValue(SALE);
    await user.click(screen.getByTestId('pos-sync-now'));
    await waitFor(() => expect(screen.queryByTestId('pos-offline-badge')).not.toBeInTheDocument());
    expect(loadQueue()).toHaveLength(0);
    expect(saleSpy).toHaveBeenLastCalledWith(expect.any(Object), queuedKey);
  });
});
