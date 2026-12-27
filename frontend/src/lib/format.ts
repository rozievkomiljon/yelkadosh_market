import type { AppliedPromo, CartItem, Locale, Product } from '../types';

const UZ_MONTHS = [
  'yanvar',
  'fevral',
  'mart',
  'aprel',
  'may',
  'iyun',
  'iyul',
  'avgust',
  'sentabr',
  'oktabr',
  'noyabr',
  'dekabr',
];

const RU_MONTHS = [
  'января',
  'февраля',
  'марта',
  'апреля',
  'мая',
  'июня',
  'июля',
  'августа',
  'сентября',
  'октября',
  'ноября',
  'декабря',
];

export function formatNumberSpaces(value: number): string {
  const safe = Number.isFinite(value) ? Math.round(value) : 0;
  const sign = safe < 0 ? '-' : '';
  const digits = Math.abs(safe).toString();
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  return `${sign}${grouped}`;
}

export function formatSom(amount: number, locale: Locale = 'uz'): string {
  const unit = locale === 'ru' ? 'сум' : "so'm";
  return `${formatNumberSpaces(amount)} ${unit}`;
}

export function formatDateUz(value?: string | null, locale: Locale = 'uz'): string {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  const day = parsed.getDate();
  const monthIdx = parsed.getMonth();
  const year = parsed.getFullYear();
  const months = locale === 'ru' ? RU_MONTHS : UZ_MONTHS;
  return `${day} ${months[monthIdx]}, ${year}`;
}

export function formatDateTimeUz(value?: string | null, locale: Locale = 'uz'): string {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  const hours = String(parsed.getHours()).padStart(2, '0');
  const mins = String(parsed.getMinutes()).padStart(2, '0');
  return `${formatDateUz(value, locale)}, ${hours}:${mins}`;
}

export function normalizeCode(raw: string): string {
  return raw.trim().toUpperCase().replace(/\s+/g, '');
}

export function getEffectivePrice(product: Product): number {
  if (typeof product.final_price === 'number' && Number.isFinite(product.final_price)) {
    return Math.max(0, Math.round(product.final_price));
  }
  return Math.max(0, Math.round(product.price));
}

export function getOriginalPrice(product: Product): number | null {
  const effective = getEffectivePrice(product);
  if (typeof product.original_price === 'number' && product.original_price > effective) {
    return Math.round(product.original_price);
  }
  if (typeof product.discount_percent === 'number' && product.discount_percent > 0 && product.discount_percent < 100) {
    if (typeof product.final_price === 'number' && product.price > product.final_price) {
      return Math.round(product.price);
    }
  }
  return null;
}

export function getDiscountPercent(product: Product): number {
  if (typeof product.discount_percent === 'number' && product.discount_percent > 0) {
    return Math.round(product.discount_percent);
  }
  const orig = getOriginalPrice(product);
  const eff = getEffectivePrice(product);
  if (orig && orig > eff) {
    return Math.round(((orig - eff) / orig) * 100);
  }
  return 0;
}

export interface CartTotals {
  subtotal: number;
  promoDiscount: number;
  cashbackUsed: number;
  total: number;
  estimatedCashback: number;
  itemsCount: number;
}

export function calcCartTotals(
  items: CartItem[],
  promo: AppliedPromo | null,
  useCashback: boolean,
  cashbackBalance: number,
  cashbackRate = 0.03,
): CartTotals {
  const subtotal = items.reduce(
    (sum, item) => sum + getEffectivePrice(item.product) * Math.max(0, Math.floor(item.quantity)),
    0,
  );
  const itemsCount = items.reduce((sum, item) => sum + Math.max(0, Math.floor(item.quantity)), 0);

  let promoDiscount = 0;
  if (promo && subtotal > 0) {
    if (promo.discountAmount > 0) {
      promoDiscount = Math.round(promo.discountAmount);
    } else if (promo.discountPercent && promo.discountPercent > 0) {
      promoDiscount = Math.round((subtotal * promo.discountPercent) / 100);
    }
    promoDiscount = Math.min(promoDiscount, subtotal);
  }

  const afterPromo = Math.max(0, subtotal - promoDiscount);

  let cashbackUsed = 0;
  if (useCashback && cashbackBalance > 0 && afterPromo > 0) {
    cashbackUsed = Math.min(Math.round(cashbackBalance), afterPromo);
  }

  const total = Math.max(0, afterPromo - cashbackUsed);
  const estimatedCashback = Math.round(total * cashbackRate);

  return {
    subtotal,
    promoDiscount,
    cashbackUsed,
    total,
    estimatedCashback,
    itemsCount,
  };
}

export function generateIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `ym-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}
