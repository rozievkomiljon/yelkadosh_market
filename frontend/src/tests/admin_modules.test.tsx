import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { NasiyaTab } from '../components/admin/NasiyaTab';
import { ProcurementTab } from '../components/admin/ProcurementTab';
import { FinancePnlPanel } from '../components/admin/FinancePnlPanel';
import { api } from '../lib/api';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: { id: 1, phone: '+998901112233', full_name: 'Owner', role: 'owner', cashback_balance: 0 },
    isAuthenticated: true,
    isStaff: true,
    isOwner: true,
    isLoading: false,
    openAuthModal: vi.fn(),
  }),
}));

describe('Admin full-automation modules', () => {
  it('renders ProcurementTab receipts list', async () => {
    vi.spyOn(api, 'getSuppliers').mockResolvedValue([]);
    vi.spyOn(api, 'getGoodsReceipts').mockResolvedValue([
      {
        id: 1,
        code: '#KR-101',
        supplier: 1,
        supplier_name: 'Baraka Agro',
        status: 'draft',
        invoice_number: 'INV-1',
        total_cost: 250000,
        note: '',
        created_at: '2026-12-27T08:00:00Z',
        items: [],
      },
    ]);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <ProcurementTab />
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByText('#KR-101')).toBeInTheDocument());
    expect(screen.getByText('Baraka Agro')).toBeInTheDocument();
  });

  it('renders NasiyaTab overdue badge and repayment button', async () => {
    vi.spyOn(api, 'getNasiyaAccounts').mockResolvedValue([
      {
        id: 5,
        customer_name: 'Akmal',
        phone: '+998901110011',
        credit_limit: 500000,
        balance: 120000,
        available_credit: 380000,
        due_days: 14,
        next_due_date: '2026-12-20',
        status_flag: 'overdue',
        is_active: true,
      },
    ]);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <NasiyaTab />
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByText('Akmal')).toBeInTheDocument());
    expect(screen.getAllByText(/120 000 so'm/).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole('button', { name: /To‘lov/i })).toBeInTheDocument();
  });

  it('renders FinancePnlPanel KPIs and dead stock table', async () => {
    vi.spyOn(api, 'getFinancePnl').mockResolvedValue({
      range: '7d',
      start_date: '2026-12-21',
      end_date: '2026-12-27',
      summary: {
        total_revenue: 900000,
        pos_revenue: 600000,
        click_collect_revenue: 300000,
        pos_orders_count: 10,
        click_collect_orders_count: 5,
        cogs: 600000,
        gross_profit: 300000,
        margin_percent: 33.3,
        refunds_count: 1,
        refunds_total: 20000,
        nasiya_issued: 100000,
        nasiya_collected: 50000,
        total_active_debt: 250000,
        overdue_debt: 50000,
        shift_discrepancy_net: -2000,
        shift_discrepancy_count: 1,
        dead_stock_count: 1,
        dead_stock_frozen_value: 80000,
      },
      daily: [],
      top_products: [],
      dead_stock: [
        {
          product_id: 9,
          slug: 'muzqaymoq',
          name_uz: 'Muzqaymoq',
          name_ru: 'Мороженое',
          category_name_uz: 'Shirinliklar',
          unit: 'dona',
          price: 12000,
          cost_price: 8000,
          available_stock: 10,
          frozen_value: 80000,
          days_without_sale: 14,
        },
      ],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <I18nProvider>
          <ToastProvider>
            <FinancePnlPanel />
          </ToastProvider>
        </I18nProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getAllByText(/300 000 so'm/).length).toBeGreaterThanOrEqual(1));
    expect(screen.getByText(/33.3%/)).toBeInTheDocument();
    expect(screen.getByText('Muzqaymoq')).toBeInTheDocument();
  });
});
