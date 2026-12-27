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

export function formatTimeOnly(value?: string | number | Date | null): string {
  if (!value) return '--:--';
  const parsed = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(parsed.getTime())) return '--:--';
  return `${String(parsed.getHours()).padStart(2, '0')}:${String(parsed.getMinutes()).padStart(2, '0')}`;
}

export function getDaysUntilExpiry(expiryDate?: string | null, now = new Date()): number | null {
  if (!expiryDate) return null;
  const isoMatch = /^(\d{4})-(\d{2})-(\d{2})/.exec(expiryDate);
  const exp = isoMatch
    ? new Date(Number(isoMatch[1]), Number(isoMatch[2]) - 1, Number(isoMatch[3]))
    : new Date(expiryDate);
  if (Number.isNaN(exp.getTime())) return null;
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const startExp = new Date(exp.getFullYear(), exp.getMonth(), exp.getDate());
  return Math.round((startExp.getTime() - startToday.getTime()) / 86_400_000);
}

export function formatElapsedMinutes(isoDate?: string | null, nowMs = Date.now()): {
  minutes: number;
  label: string;
  urgency: 'normal' | 'warning' | 'critical';
} {
  if (!isoDate) return { minutes: 0, label: '0m', urgency: 'normal' };
  const parsed = new Date(isoDate).getTime();
  if (Number.isNaN(parsed)) return { minutes: 0, label: '0m', urgency: 'normal' };
  const minutes = Math.max(0, Math.floor((nowMs - parsed) / 60_000));
  const hours = Math.floor(minutes / 60);
  const remMins = minutes % 60;
  const label = hours > 0 ? `${hours}h ${remMins}m` : `${minutes}m`;
  const urgency: 'normal' | 'warning' | 'critical' =
    minutes >= 25 ? 'critical' : minutes >= 10 ? 'warning' : 'normal';
  return { minutes, label, urgency };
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

export function getQuickDiscountPreview(price: number, percent = 25): {
  oldPrice: number;
  newPrice: number;
  saving: number;
} {
  const safePrice = Math.max(0, Math.round(price));
  const safePercent = Math.min(90, Math.max(1, percent));
  const newPrice = Math.max(100, Math.round((safePrice * (100 - safePercent)) / 100));
  return {
    oldPrice: safePrice,
    newPrice,
    saving: Math.max(0, safePrice - newPrice),
  };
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
  const estimatedCashback = Math.floor(total * cashbackRate);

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

export function getLocalIsoDate(offsetDays = 0, now = new Date()): string {
  const dt = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  dt.setDate(dt.getDate() + offsetDays);
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, '0');
  const d = String(dt.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function formatUzPhoneInput(raw: string): string {
  const digits = raw.replace(/\D/g, '');
  const local = digits.startsWith('998') ? digits.slice(3, 12) : digits.slice(0, 9);
  const p1 = local.slice(0, 2);
  const p2 = local.slice(2, 5);
  const p3 = local.slice(5, 7);
  const p4 = local.slice(7, 9);
  return ['+998', p1, p2, p3, p4].filter(Boolean).join(' ');
}

export interface PickupCountdownResult {
  minutesLeft: number;
  label: string;
  urgency: 'normal' | 'warning' | 'overdue';
}

export function getPickupCountdown(
  pickupDate?: string | null,
  endTime?: string | null,
  locale: Locale = 'uz',
  nowMs = Date.now(),
): PickupCountdownResult | null {
  if (!pickupDate || !endTime) return null;
  const dateMatch = /^(\d{4})-(\d{2})-(\d{2})/.exec(pickupDate);
  const timeMatch = /^(\d{1,2}):(\d{2})/.exec(endTime);
  if (!dateMatch || !timeMatch) return null;
  const target = new Date(
    Number(dateMatch[1]),
    Number(dateMatch[2]) - 1,
    Number(dateMatch[3]),
    Number(timeMatch[1]),
    Number(timeMatch[2]),
  ).getTime();
  if (Number.isNaN(target)) return null;

  const diffMin = Math.round((target - nowMs) / 60_000);
  if (diffMin < 0) {
    return {
      minutesLeft: diffMin,
      label: locale === 'ru' ? 'Опаздывает' : 'Kechikmoqda',
      urgency: 'overdue',
    };
  }
  const hours = Math.floor(diffMin / 60);
  const mins = diffMin % 60;
  let label: string;
  if (hours >= 24) {
    const days = Math.floor(hours / 24);
    label = locale === 'ru' ? `через ${days} д.` : `${days} kundan so'ng`;
  } else if (hours > 0) {
    label =
      locale === 'ru'
        ? `${hours} ч ${mins} мин`
        : `${hours} soat ${mins} daq qoldi`;
  } else {
    label = locale === 'ru' ? `${mins} мин осталось` : `${mins} daq qoldi`;
  }
  const urgency: PickupCountdownResult['urgency'] = diffMin <= 30 ? 'warning' : 'normal';
  return { minutesLeft: diffMin, label, urgency };
}

export function getPaymentMethodLabel(
  method?: string | null,
  locale: Locale = 'uz',
): { short: string; full: string; tone: 'success' | 'info' | 'warning' | 'neutral' } {
  const m = String(method || 'cash').toLowerCase();
  if (m === 'card') {
    return {
      short: locale === 'ru' ? 'КАРТА' : 'KARTA',
      full: locale === 'ru' ? 'При получении: Карта (терминал)' : 'Olib ketishda: Karta (terminal)',
      tone: 'info',
    };
  }
  if (m === 'nasiya') {
    return {
      short: locale === 'ru' ? 'НАСИЕ' : 'NASIYA',
      full: locale === 'ru' ? 'В долг (Насие)' : 'Qarzga (Nasiya)',
      tone: 'warning',
    };
  }
  if (m === 'online') {
    return {
      short: locale === 'ru' ? 'ОНЛАЙН' : 'ONLAYN',
      full: locale === 'ru' ? 'Онлайн оплата' : "Onlayn to'lov",
      tone: 'info',
    };
  }
  return {
    short: locale === 'ru' ? 'НАЛИЧНЫЕ' : 'NAQD',
    full: locale === 'ru' ? 'При получении: Наличные' : 'Olib ketishda: Naqd',
    tone: 'success',
  };
}
