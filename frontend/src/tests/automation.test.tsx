import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { I18nProvider } from '../i18n';
import { CartProvider } from '../lib/cart';
import { ProductCard } from '../components/domain/ProductCard';
import type { Product } from '../types';

function isoDaysFromToday(days: number): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + days);
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, '0');
  const d = String(dt.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

describe('Market Automation UI components', () => {
  it('renders FEFO expiring pill, low-stock count and savings on ProductCard', () => {
    const product: Product = {
      id: 99,
      slug: 'sut-fefo',
      name_uz: 'Sut 1L',
      name_ru: 'Молоко 1л',
      price: 12000,
      original_price: 16000,
      discount_percent: 25,
      stock: 3,
      unit_label: '1 l',
      is_flash_sale: true,
      nearest_expiry_date: isoDaysFromToday(1),
    };

    render(
      <I18nProvider>
        <CartProvider>
          <ProductCard product={product} />
        </CartProvider>
      </I18nProvider>,
    );

    expect(screen.getByText('-25%')).toBeInTheDocument();
    expect(screen.getByText('Tezkor sotuv')).toBeInTheDocument();
    expect(screen.getByText(/Kam qoldi · 3/)).toBeInTheDocument();
    expect(screen.getByText(/1 kun qoldi/)).toBeInTheDocument();
    expect(screen.getByText(/Tejang: 4 000 so'm/)).toBeInTheDocument();

    const addBtn = screen.getByRole('button', { name: /Savatga/i });
    expect(addBtn.className).toMatch(/min-h-\[44px\]|h-\[44px\]|min-h-\[48px\]|touch-target/);
  });
});
