import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { I18nProvider } from '../i18n';
import { ToastProvider } from '../lib/toast';
import { CartProvider } from '../lib/cart';
import { ProductRequestCard } from '../components/domain/ProductRequestCard';
import { CatalogPage } from '../pages/CatalogPage';
import { api } from '../lib/api';

vi.mock('../lib/auth', () => ({
  useAuth: () => ({
    user: null,
    isAuthenticated: false,
    isStaff: false,
    isOwner: false,
    isLoading: false,
    openAuthModal: vi.fn(),
    refreshMe: vi.fn(),
  }),
}));

function wrap(ui: React.ReactElement, route = '/catalog') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <ToastProvider>
          <CartProvider>
            <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
          </CartProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

describe('ProductRequestCard (Topilmagan tovarni so\'rash)', () => {
  it('submits the request and shows the success state', async () => {
    const createSpy = vi.spyOn(api, 'createProductRequest').mockResolvedValue({
      id: 1,
      query_text: 'grechka',
      count: 1,
      status: 'new',
      created: true,
      detail: 'Rahmat!',
    });
    const user = userEvent.setup();
    wrap(<ProductRequestCard initialQuery="grechka" />);

    expect(screen.getByTestId('product-request-query')).toHaveValue('grechka');
    await user.type(screen.getByPlaceholderText('Ismingiz'), 'Ali');
    await user.click(screen.getByTestId('product-request-submit'));

    await waitFor(() => expect(screen.getByTestId('product-request-success')).toBeInTheDocument());
    expect(createSpy).toHaveBeenCalledWith(
      expect.objectContaining({ query_text: 'grechka', customer_name: 'Ali' }),
    );
  });

  it('disables submit until the query has at least 2 characters', () => {
    wrap(<ProductRequestCard initialQuery="a" />);
    expect(screen.getByTestId('product-request-submit')).toBeDisabled();
  });
});

describe('CatalogPage empty-search demand capture', () => {
  it('renders the request card when a search returns zero results', async () => {
    vi.spyOn(api, 'getProducts').mockResolvedValue([]);
    vi.spyOn(api, 'getCategories').mockResolvedValue([]);
    vi.spyOn(api, 'getFavorites').mockResolvedValue([]);

    wrap(<CatalogPage />, '/catalog?search=grechka');

    await waitFor(() => expect(screen.getByTestId('product-request-card')).toBeInTheDocument());
    expect(screen.getByText('Topilmadimi? Bizga ayting — olib kelamiz!')).toBeInTheDocument();
    expect(screen.getByTestId('product-request-query')).toHaveValue('grechka');
  });
});
