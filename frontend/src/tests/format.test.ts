import { describe, expect, it } from 'vitest';
import {
  calcCartTotals,
  formatDateUz,
  formatElapsedMinutes,
  formatNumberSpaces,
  formatSom,
  getDaysUntilExpiry,
  getDiscountPercent,
  getEffectivePrice,
  getOriginalPrice,
  getQuickDiscountPreview,
  normalizeCode,
} from '../lib/format';
import type { CartItem, Product } from '../types';

const makeProduct = (overrides: Partial<Product> = {}): Product => ({
  id: 1,
  slug: 'test-product',
  name_uz: 'Test mahsulot',
  name_ru: 'Тестовый товар',
  price: 14000,
  stock: 10,
  ...overrides,
});

describe('format utilities', () => {
  it('formats Uzbek som integers with spaces', () => {
    expect(formatSom(14000)).toBe("14 000 so'm");
    expect(formatSom(48000)).toBe("48 000 so'm");
    expect(formatSom(1250000)).toBe("1 250 000 so'm");
    expect(formatSom(0)).toBe("0 so'm");
    expect(formatSom(14000.6)).toBe("14 001 so'm");
  });

  it('formats Russian currency label', () => {
    expect(formatSom(14000, 'ru')).toBe('14 000 сум');
    expect(formatNumberSpaces(-5500)).toBe('-5 500');
  });

  it('handles non-finite numbers safely', () => {
    expect(formatSom(Number.NaN)).toBe("0 so'm");
    expect(formatSom(Number.POSITIVE_INFINITY)).toBe("0 so'm");
  });

  it('normalizes promo and order codes', () => {
    expect(normalizeCode('  yelka 10  ')).toBe('YELKA10');
    expect(normalizeCode('ym-104')).toBe('YM-104');
  });

  it('formats dates in Uzbek and Russian', () => {
    expect(formatDateUz('2026-05-15T10:00:00Z', 'uz')).toBe('15 may, 2026');
    expect(formatDateUz('2026-05-15T10:00:00Z', 'ru')).toBe('15 мая, 2026');
    expect(formatDateUz(null)).toBe('—');
    expect(formatDateUz('not-a-date')).toBe('not-a-date');
  });

  it('resolves effective, original price and discount percent', () => {
    const discounted = makeProduct({
      price: 20000,
      final_price: 15000,
      original_price: 20000,
      discount_percent: 25,
    });
    expect(getEffectivePrice(discounted)).toBe(15000);
    expect(getOriginalPrice(discounted)).toBe(20000);
    expect(getDiscountPercent(discounted)).toBe(25);

    const inferred = makeProduct({ price: 10000, original_price: 12500 });
    expect(getDiscountPercent(inferred)).toBe(20);
  });
});

describe('calcCartTotals', () => {
  const items: CartItem[] = [
    { product: makeProduct({ id: 1, price: 14000 }), quantity: 2 },
    { product: makeProduct({ id: 2, price: 20000, final_price: 15000 }), quantity: 1 },
  ]; // subtotal = 28000 + 15000 = 43000

  it('calculates base subtotal, total, itemsCount and 3% cashback', () => {
    const res = calcCartTotals(items, null, false, 0);
    expect(res.subtotal).toBe(43000);
    expect(res.promoDiscount).toBe(0);
    expect(res.cashbackUsed).toBe(0);
    expect(res.total).toBe(43000);
    expect(res.itemsCount).toBe(3);
    expect(res.estimatedCashback).toBe(1290);
  });

  it('applies fixed promo discount and caps at subtotal', () => {
    const res = calcCartTotals(items, { code: 'YELKA10', discountAmount: 4300 }, false, 0);
    expect(res.promoDiscount).toBe(4300);
    expect(res.total).toBe(38700);

    const capped = calcCartTotals(items, { code: 'MEGA', discountAmount: 99999 }, false, 0);
    expect(capped.promoDiscount).toBe(43000);
    expect(capped.total).toBe(0);
  });

  it('applies percentage promo when discountAmount is 0', () => {
    const res = calcCartTotals(
      items,
      { code: 'YELKA10', discountAmount: 0, discountPercent: 10 },
      false,
      0,
    );
    expect(res.promoDiscount).toBe(4300);
    expect(res.total).toBe(38700);
  });

  it('applies cashback after promo without producing negative totals', () => {
    const res = calcCartTotals(
      items,
      { code: 'YELKA10', discountAmount: 3000 },
      true,
      10000,
    );
    expect(res.cashbackUsed).toBe(10000);
    expect(res.total).toBe(30000);

    const overflow = calcCartTotals(items, null, true, 100000);
    expect(overflow.cashbackUsed).toBe(43000);
    expect(overflow.total).toBe(0);
  });

  it('handles empty cart cleanly', () => {
    const res = calcCartTotals([], { code: 'YELKA10', discountAmount: 5000 }, true, 5000);
    expect(res.subtotal).toBe(0);
    expect(res.promoDiscount).toBe(0);
    expect(res.cashbackUsed).toBe(0);
    expect(res.total).toBe(0);
    expect(res.itemsCount).toBe(0);
  });
});

describe('automation utilities', () => {
  it('computes days until expiry relative to given date', () => {
    const now = new Date(2026, 11, 27, 9, 0, 0);
    expect(getDaysUntilExpiry('2026-12-27', now)).toBe(0);
    expect(getDaysUntilExpiry('2026-12-29', now)).toBe(2);
    expect(getDaysUntilExpiry('2026-12-25', now)).toBe(-2);
    expect(getDaysUntilExpiry(null, now)).toBeNull();
  });

  it('computes elapsed wait timer labels and urgency', () => {
    const nowMs = new Date('2026-12-27T10:00:00Z').getTime();
    expect(formatElapsedMinutes('2026-12-27T09:55:00Z', nowMs)).toEqual({
      minutes: 5,
      label: '5m',
      urgency: 'normal',
    });
    expect(formatElapsedMinutes('2026-12-27T09:42:00Z', nowMs)).toEqual({
      minutes: 18,
      label: '18m',
      urgency: 'warning',
    });
    expect(formatElapsedMinutes('2026-12-27T09:20:00Z', nowMs)).toEqual({
      minutes: 40,
      label: '40m',
      urgency: 'critical',
    });
  });

  it('computes quick -25% discount preview accurately', () => {
    expect(getQuickDiscountPreview(20000, 25)).toEqual({
      oldPrice: 20000,
      newPrice: 15000,
      saving: 5000,
    });
    expect(getQuickDiscountPreview(14000, 25)).toEqual({
      oldPrice: 14000,
      newPrice: 10500,
      saving: 3500,
    });
  });
});
