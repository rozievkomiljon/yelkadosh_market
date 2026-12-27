import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowLeft,
  ArrowRight,
  Banknote,
  BookOpen,
  Calendar,
  CheckCircle2,
  CreditCard,
  Plus,
  ShoppingBag,
  Sparkles,
  Tag,
  Trash2,
  Zap,
} from 'lucide-react';
import type { PaymentMethod, Product } from '../../types';
import { useCart } from '../../lib/cart';
import { useAuth } from '../../lib/auth';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { api, ApiError, ONLINE_PAYMENTS_ENABLED } from '../../lib/api';
import {
  formatSom,
  formatUzPhoneInput,
  generateIdempotencyKey,
  getDaysUntilExpiry,
  getEffectivePrice,
  getLocalIsoDate,
  getOriginalPrice,
  normalizeCode,
} from '../../lib/format';
import { Badge, Button, Drawer } from '../ui';
import { ProductMedia } from './ProductMedia';
import { QtyStepper } from './QtyStepper';

type DrawerStep = 'cart' | 'checkout';

const QUICK_NOTES_UZ = ['Kesilgan non', 'Pishganroq meva', 'Kichik paket'];
const QUICK_NOTES_RU = ['Нарезанный хлеб', 'Спелые фрукты', 'Маленький пакет'];
const PROMO_BONUS_THRESHOLD = 100_000;

const COMPLEMENTARY_CATEGORIES: Record<string, string[]> = {
  'sabzavot-meva': ['sut-mahsulotlari', 'non-pishiriq', 'gosht-parranda'],
  'sut-mahsulotlari': ['non-pishiriq', 'shirinliklar', 'sabzavot-meva'],
  'non-pishiriq': ['sut-mahsulotlari', 'shirinliklar', 'ichimliklar'],
  'gosht-parranda': ['baqqollik', 'sabzavot-meva', 'ichimliklar'],
  ichimliklar: ['shirinliklar', 'non-pishiriq', 'sabzavot-meva'],
  baqqollik: ['gosht-parranda', 'sabzavot-meva', 'ichimliklar'],
  shirinliklar: ['ichimliklar', 'sut-mahsulotlari', 'non-pishiriq'],
};

export const CartDrawer: React.FC = () => {
  const navigate = useNavigate();
  const { locale, t, pick } = useI18n();
  const { user, refreshMe } = useAuth();
  const { showToast } = useToast();
  const {
    items,
    isOpen,
    promo,
    closeCart,
    addItem,
    setQuantity,
    removeItem,
    setPromo,
    clearCart,
    getTotals,
  } = useCart();

  const [step, setStep] = useState<DrawerStep>('cart');
  const [pickupDay, setPickupDay] = useState<'today' | 'tomorrow'>('today');
  const [upsellCategory, setUpsellCategory] = useState<string>('smart');
  const [promoInput, setPromoInput] = useState(promo?.code || '');
  const [promoLoading, setPromoLoading] = useState(false);
  const [promoError, setPromoError] = useState<string | null>(null);
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [customerName, setCustomerName] = useState('');
  const [customerPhone, setCustomerPhone] = useState('+998 ');
  const [note, setNote] = useState('');
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>('cash');
  const [useCashback, setUseCashback] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ slot?: string; name?: string; phone?: string }>({});

  const pickupDateIso = useMemo(
    () => getLocalIsoDate(pickupDay === 'tomorrow' ? 1 : 0),
    [pickupDay],
  );

  // Reset to cart stage whenever drawer opens fresh
  useEffect(() => {
    if (isOpen && items.length > 0 && step === 'checkout') {
      // Keep checkout if already navigating within open session
    } else if (!isOpen) {
      setStep('cart');
    }
  }, [isOpen, items.length, step]);

  const { data: slots = [], isLoading: slotsLoading } = useQuery({
    queryKey: ['pickup-slots', pickupDateIso],
    queryFn: () => api.getPickupSlots(pickupDateIso),
    enabled: isOpen,
    staleTime: 30_000,
  });

  const { data: catalogProducts = [] } = useQuery({
    queryKey: ['cart-upsell-products'],
    queryFn: () => api.getProducts({ in_stock: true, sort: 'popular' }),
    enabled: isOpen && items.length > 0,
    staleTime: 120_000,
  });

  const recommendedCategories = useMemo<string[]>(() => {
    const cartSlugs = new Set(items.map((i) => i.product.category_slug).filter(Boolean) as string[]);
    const targets: string[] = [];
    for (const slug of cartSlugs) {
      for (const comp of COMPLEMENTARY_CATEGORIES[slug] || []) {
        if (!targets.includes(comp)) targets.push(comp);
      }
    }
    return targets;
  }, [items]);

  const upsellChipOptions = useMemo(() => {
    const inCartIds = new Set(items.map((i) => i.product.id));
    const seen = new Map<string, string>();
    for (const p of catalogProducts) {
      if (inCartIds.has(p.id) || p.stock <= 0 || !p.category_slug) continue;
      if (!seen.has(p.category_slug)) {
        seen.set(
          p.category_slug,
          pick(p.category_name_uz || p.category_slug, p.category_name_ru || p.category_slug),
        );
      }
    }
    const ordered: Array<{ slug: string; label: string }> = [];
    for (const slug of recommendedCategories) {
      const label = seen.get(slug);
      if (label) {
        ordered.push({ slug, label });
        seen.delete(slug);
      }
    }
    for (const [slug, label] of seen.entries()) {
      ordered.push({ slug, label });
    }
    return ordered.slice(0, 4);
  }, [catalogProducts, items, pick, recommendedCategories]);

  const upsellProducts = useMemo<Product[]>(() => {
    const inCartIds = new Set(items.map((i) => i.product.id));
    const candidates = catalogProducts.filter((p) => !inCartIds.has(p.id) && p.stock > 0);
    if (upsellCategory !== 'smart') {
      return candidates.filter((p) => p.category_slug === upsellCategory).slice(0, 4);
    }
    const compSet = new Set(recommendedCategories);
    const keywords = ['non', 'sut', 'tuxum', 'хлеб', 'молоко', 'яйц'];
    const byCategory = candidates.filter((p) => p.category_slug && compSet.has(p.category_slug));
    const byKeyword = candidates.filter((p) =>
      keywords.some((kw) => `${p.name_uz} ${p.name_ru}`.toLowerCase().includes(kw)),
    );
    const merged: Product[] = [];
    for (const p of [...byCategory, ...byKeyword, ...candidates]) {
      if (!merged.some((m) => m.id === p.id)) merged.push(p);
    }
    return merged.slice(0, 4);
  }, [catalogProducts, items, recommendedCategories, upsellCategory]);

  useEffect(() => {
    if (user) {
      if (!customerName) setCustomerName(user.full_name || '');
      if (customerPhone === '+998 ' || !customerPhone) {
        setCustomerPhone(formatUzPhoneInput(user.phone || ''));
      }
    }
  }, [user, customerName, customerPhone]);

  useEffect(() => {
    if (slots.length > 0) {
      const currentValid = slots.find((s) => s.id === selectedSlotId && s.is_available !== false);
      if (!currentValid) {
        const firstAvailable = slots.find((s) => s.is_available !== false) ?? slots[0];
        setSelectedSlotId(firstAvailable.id);
      }
    }
  }, [slots, selectedSlotId]);

  const cashbackBalance = user?.cashback_balance ?? 0;
  const totals = useMemo(
    () => getTotals(useCashback, cashbackBalance),
    [getTotals, useCashback, cashbackBalance],
  );

  const itemSavings = useMemo(
    () =>
      items.reduce((sum, { product, quantity }) => {
        const orig = getOriginalPrice(product);
        const eff = getEffectivePrice(product);
        if (orig && orig > eff) {
          return sum + (orig - eff) * quantity;
        }
        return sum;
      }, 0),
    [items],
  );
  const totalSavings = itemSavings + totals.promoDiscount + totals.cashbackUsed;

  const handleApplyPromo = async (overrideCode?: string) => {
    const code = normalizeCode(overrideCode ?? promoInput);
    if (!code) return;
    setPromoInput(code);
    setPromoLoading(true);
    setPromoError(null);
    try {
      const res = await api.validatePromo({ code, subtotal: totals.subtotal });
      if (res.valid) {
        setPromo({
          code: res.code || code,
          discountAmount: res.discount_amount || 0,
          discountPercent: res.discount_percent,
          message: res.message,
        });
        showToast(`${t.cart.promoApplied}: ${res.code || code}`, 'success');
      } else {
        setPromo(null);
        setPromoError(res.message || t.cart.promoInvalid);
      }
    } catch (err) {
      setPromo(null);
      setPromoError(err instanceof ApiError ? err.message : t.cart.promoInvalid);
    } finally {
      setPromoLoading(false);
    }
  };

  const toggleQuickNote = (chip: string) => {
    setNote((prev) => {
      const parts = prev
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      if (parts.includes(chip)) {
        return parts.filter((s) => s !== chip).join(', ');
      }
      return [...parts, chip].join(', ');
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (items.length === 0) return;

    const nextFieldErrors: { slot?: string; name?: string; phone?: string } = {};
    if (!selectedSlotId) nextFieldErrors.slot = t.cart.validationSlot;
    if (!customerName.trim()) nextFieldErrors.name = t.cart.validationName;
    const digitsOnly = customerPhone.replace(/\D/g, '');
    if (digitsOnly.length < 12) {
      nextFieldErrors.phone =
        locale === 'ru'
          ? 'Введите полный номер (+998 XX XXX XX XX)'
          : "To'liq telefon raqamini kiriting (+998 XX XXX XX XX)";
    }

    if (Object.keys(nextFieldErrors).length > 0) {
      setFieldErrors(nextFieldErrors);
      setFormError(nextFieldErrors.slot || nextFieldErrors.name || nextFieldErrors.phone || null);
      return;
    }

    setFieldErrors({});
    setSubmitting(true);
    try {
      const idempotencyKey = generateIdempotencyKey();
      const order = await api.createOrder(
        {
          items: items.map((item) => ({
            product_id: item.product.id,
            quantity: item.quantity,
          })),
          pickup_slot_id: selectedSlotId!,
          pickup_date: pickupDateIso,
          customer_name: customerName.trim(),
          customer_phone: `+${digitsOnly}`,
          payment_method: paymentMethod,
          promo_code: promo?.code,
          use_cashback: useCashback && cashbackBalance > 0,
          note: note.trim() || undefined,
        },
        idempotencyKey,
      );

      clearCart();
      setPromoInput('');
      setNote('');
      setUseCashback(false);
      setStep('cart');
      closeCart();
      showToast(t.cart.orderCreated, 'success');
      if (user) {
        void refreshMe();
      }
      const tokenQs = order.tracking_token ? `?token=${encodeURIComponent(order.tracking_token)}` : '';
      navigate(`/orders/${encodeURIComponent(order.code.replace(/^#/, ''))}${tokenQs}`);
    } catch (err) {
      const message = err instanceof ApiError ? err.message : t.common.errorGeneric;
      setFormError(message);
      showToast(message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const quickNotes = locale === 'ru' ? QUICK_NOTES_RU : QUICK_NOTES_UZ;
  const drawerTitle =
    step === 'cart'
      ? t.cart.title
      : locale === 'ru'
        ? 'Оформление и время'
        : 'Band qilish va Vaqt';

  return (
    <Drawer
      open={isOpen}
      onClose={closeCart}
      title={drawerTitle}
      subtitle={`${totals.itemsCount} ${t.common.itemsCount}`}
      footer={
        items.length > 0 ? (
          <div className="space-y-3">
            {/* Step indicator pills */}
            <div className="flex items-center justify-between text-xs">
              <span className="text-brand-body">{t.cart.total}</span>
              <span className="font-display text-lg font-extrabold text-brand-ink tabular-nums">
                {formatSom(totals.total, locale)}
              </span>
            </div>

            {totals.estimatedCashback > 0 && (
              <div className="flex items-center justify-between rounded-xl bg-brand-green-soft px-3 py-1.5 text-xs font-semibold text-emerald-800">
                <span className="inline-flex items-center gap-1.5">
                  <Sparkles className="h-3.5 w-3.5 text-brand-green" />
                  {t.cart.cashbackEarnPreview} (+3%)
                </span>
                <span className="tabular-nums">+{formatSom(totals.estimatedCashback, locale)}</span>
              </div>
            )}

            {step === 'cart' ? (
              <Button
                variant="primary"
                size="lg"
                fullWidth
                className="min-h-[48px] font-bold"
                rightIcon={<ArrowRight className="h-4 w-4" />}
                onClick={() => setStep('checkout')}
              >
                {locale === 'ru' ? 'Выбрать время самовывоза' : 'Davom etish: Vaqt tanlash'}
              </Button>
            ) : (
              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="min-h-[48px] px-3"
                  onClick={() => setStep('cart')}
                  aria-label="Back to cart"
                >
                  <ArrowLeft className="h-4 w-4" />
                </Button>
                <Button
                  type="submit"
                  form="ym-checkout-form"
                  variant="primary"
                  size="lg"
                  fullWidth
                  className="min-h-[48px] font-bold"
                  isLoading={submitting}
                >
                  {submitting
                    ? t.cart.submitting
                    : `${t.cart.submit} · ${formatSom(totals.total, locale)}`}
                </Button>
              </div>
            )}
          </div>
        ) : undefined
      }
    >
      {items.length === 0 ? (
        <div className="flex h-full flex-col items-center justify-center py-12 text-center">
          <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
            <ShoppingBag className="h-8 w-8" />
          </div>
          <h3 className="font-display text-lg font-bold text-brand-ink">{t.cart.emptyTitle}</h3>
          <p className="mt-1.5 max-w-xs text-sm text-brand-body">{t.cart.emptyDesc}</p>
          <Button
            className="mt-6 min-h-[44px]"
            onClick={() => {
              closeCart();
              navigate('/catalog');
            }}
          >
            {t.cart.goToCatalog}
          </Button>
        </div>
      ) : (
        <div className="space-y-4">
          {/* 2-Stage Progress Tabs */}
          <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-slate-100 p-1 text-xs font-bold">
            <button
              type="button"
              onClick={() => setStep('cart')}
              className={`min-h-[38px] rounded-lg transition-all ${
                step === 'cart' ? 'bg-white text-brand-ink shadow-sm' : 'text-slate-500'
              }`}
            >
              1. {locale === 'ru' ? 'Корзина' : 'Savat'} ({totals.itemsCount})
            </button>
            <button
              type="button"
              onClick={() => setStep('checkout')}
              className={`min-h-[38px] rounded-lg transition-all ${
                step === 'checkout' ? 'bg-white text-brand-ink shadow-sm' : 'text-slate-500'
              }`}
            >
              2. {locale === 'ru' ? 'Время и оплата' : 'Vaqt va to‘lov'}
            </button>
          </div>

          {step === 'cart' ? (
            <div className="space-y-4">
              {/* Savings Banner */}
              {totalSavings > 0 && (
                <div
                  data-testid="cart-savings-banner"
                  className="flex items-center justify-between rounded-2xl border border-emerald-200 bg-brand-green-soft px-4 py-2.5 text-sm font-bold text-emerald-900 tabular-nums"
                >
                  <span className="inline-flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-brand-green" />
                    {locale === 'ru' ? 'Вы экономите' : 'Tejang'}
                  </span>
                  <span>{formatSom(totalSavings, locale)}</span>
                </div>
              )}

              {/* Subtle Cashback / Promo Threshold Progress Bar */}
              {(() => {
                const progressPct = Math.min(100, Math.round((totals.subtotal / PROMO_BONUS_THRESHOLD) * 100));
                const remaining = Math.max(0, PROMO_BONUS_THRESHOLD - totals.subtotal);
                const unlocked = remaining === 0;
                return (
                  <div
                    data-testid="cart-promo-progress"
                    className={`rounded-2xl border px-3.5 py-2.5 text-xs ${
                      unlocked
                        ? 'border-emerald-200 bg-emerald-50/80 text-emerald-900'
                        : 'border-amber-200/80 bg-amber-50/70 text-amber-950'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 font-semibold">
                      <span className="inline-flex items-center gap-1.5">
                        <Sparkles className={`h-3.5 w-3.5 shrink-0 ${unlocked ? 'text-brand-green' : 'text-brand-amber'}`} />
                        {unlocked
                          ? locale === 'ru'
                            ? 'Бонус 3% и промокод YELKA10 активны!'
                            : "3% keshbek va YELKA10 (-10%) tayyor!"
                          : locale === 'ru'
                            ? `Ещё ${formatSom(remaining, locale)} — YELKA10 и 3% кешбэк`
                            : `Yana ${formatSom(remaining, locale)} — YELKA10 va 3% bonus`}
                      </span>
                      <span className="shrink-0 font-bold tabular-nums">{progressPct}%</span>
                    </div>
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-white/80">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${
                          unlocked ? 'bg-brand-green' : 'bg-brand-amber'
                        }`}
                        style={{ width: `${progressPct}%` }}
                      />
                    </div>
                  </div>
                );
              })()}

              {/* Rich Item Cards */}
              <div className="space-y-2.5">
                {items.map(({ product, quantity }) => {
                  const name = pick(product.name_uz, product.name_ru);
                  const price = getEffectivePrice(product);
                  const oldPrice = getOriginalPrice(product);
                  const daysLeft = getDaysUntilExpiry(product.nearest_expiry_date);
                  const lowStock = product.stock > 0 && product.stock <= 5;
                  return (
                    <div
                      key={product.id}
                      className="flex gap-3 rounded-2xl border border-brand-border bg-white p-3 transition-colors hover:border-slate-300"
                    >
                      <ProductMedia
                        src={product.image}
                        alt={name}
                        categorySlug={product.category_slug}
                        className="h-20 w-20 shrink-0 rounded-xl"
                      />
                      <div className="flex min-w-0 flex-1 flex-col justify-between">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="line-clamp-2 text-sm font-semibold leading-snug text-brand-ink">
                              {name}
                            </p>
                            <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] tabular-nums">
                              <span className="font-semibold text-brand-ink">
                                {formatSom(price, locale)}
                              </span>
                              {oldPrice && (
                                <span className="text-slate-400 line-through">
                                  {formatSom(oldPrice, locale)}
                                </span>
                              )}
                              {product.unit_label && (
                                <span className="text-slate-400">/ {product.unit_label}</span>
                              )}
                            </div>
                            {(lowStock || (daysLeft !== null && daysLeft <= 3 && daysLeft >= 0)) && (
                              <div className="mt-1.5 flex flex-wrap gap-1">
                                {daysLeft !== null && daysLeft <= 3 && daysLeft >= 0 && (
                                  <Badge variant="warning" className="px-2 py-0.5 text-[10px]">
                                    {locale === 'ru' ? `${daysLeft} дн.` : `${daysLeft} kun qoldi`}
                                  </Badge>
                                )}
                                {lowStock && (
                                  <Badge variant="danger" className="px-2 py-0.5 text-[10px]">
                                    {locale === 'ru' ? `Осталось ${product.stock}` : `${product.stock} ta qoldi`}
                                  </Badge>
                                )}
                              </div>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => removeItem(product.id)}
                            aria-label={t.common.remove}
                            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-slate-400 hover:bg-red-50 hover:text-brand-danger"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                        <div className="mt-2 flex items-center justify-between gap-2">
                          <span className="text-sm font-extrabold text-brand-ink tabular-nums">
                            {formatSom(price * quantity, locale)}
                          </span>
                          <QtyStepper
                            value={quantity}
                            max={product.stock}
                            decrementLabel={t.orders.qtyDec}
                            incrementLabel={t.orders.qtyInc}
                            onChange={(next) => setQuantity(product.id, next)}
                          />
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Promo Code */}
              <section className="rounded-2xl border border-brand-border bg-brand-surface p-3.5">
                <label className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-slate-600">
                  <Tag className="h-3.5 w-3.5 text-brand-amber" />
                  <span>{t.promos.promoHintLabel.replace(':', '')}</span>
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={promoInput}
                    onChange={(e) => {
                      setPromoInput(e.target.value.toUpperCase());
                      if (promoError) setPromoError(null);
                    }}
                    placeholder={t.cart.promoPlaceholder}
                    className="min-h-[44px] flex-1 rounded-xl border border-brand-border bg-white px-3 text-sm font-semibold uppercase tracking-wide text-brand-ink placeholder:font-normal placeholder:normal-case focus:border-brand-green focus:outline-none"
                  />
                  <Button
                    variant="dark"
                    size="sm"
                    className="min-h-[44px]"
                    isLoading={promoLoading}
                    onClick={() => void handleApplyPromo()}
                  >
                    {t.common.apply}
                  </Button>
                </div>
                {!promo && !promoLoading && (
                  <button
                    type="button"
                    onClick={() => void handleApplyPromo('YELKA10')}
                    className="mt-2.5 inline-flex min-h-[34px] items-center gap-1.5 rounded-full border border-dashed border-amber-400 bg-brand-amber-soft px-3 text-xs font-bold text-amber-900 transition-colors hover:bg-amber-100"
                  >
                    <Tag className="h-3 w-3" />
                    <span>{t.cart.promoHintApply}</span>
                  </button>
                )}
                {promo && (
                  <div className="mt-2 flex items-center justify-between gap-2 text-xs font-medium text-emerald-700">
                    <span className="inline-flex items-center gap-1">
                      <CheckCircle2 className="h-4 w-4" />
                      {t.cart.promoApplied}: <strong>{promo.code}</strong>
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        setPromo(null);
                        setPromoInput('');
                      }}
                      className="font-semibold text-slate-500 hover:text-brand-danger"
                    >
                      {t.common.remove}
                    </button>
                  </div>
                )}
                {promoError && <p className="mt-2 text-xs font-medium text-brand-danger">{promoError}</p>}
              </section>

              {/* Smart Category-Based Upsell Strip */}
              {(upsellProducts.length > 0 || upsellChipOptions.length > 0) && (
                <section className="space-y-2" data-testid="cart-upsell-section">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    {locale === 'ru' ? 'Рекомендуем к заказу' : 'Savatga mos qo‘shimchalar'}
                  </h4>
                  {upsellChipOptions.length > 0 && (
                    <div className="no-scrollbar flex gap-1.5 overflow-x-auto pb-0.5">
                      <button
                        type="button"
                        onClick={() => setUpsellCategory('smart')}
                        className={`min-h-[30px] shrink-0 rounded-pill border px-2.5 text-[11px] font-bold transition-colors ${
                          upsellCategory === 'smart'
                            ? 'border-brand-ink bg-brand-ink text-white'
                            : 'border-brand-border bg-white text-slate-600 hover:border-slate-300'
                        }`}
                      >
                        {locale === 'ru' ? 'Подборка' : 'Tavsiya'}
                      </button>
                      {upsellChipOptions.map((chip) => (
                        <button
                          key={chip.slug}
                          type="button"
                          onClick={() => setUpsellCategory(chip.slug)}
                          className={`min-h-[30px] shrink-0 rounded-pill border px-2.5 text-[11px] font-bold transition-colors ${
                            upsellCategory === chip.slug
                              ? 'border-brand-green bg-brand-green text-white'
                              : 'border-brand-border bg-white text-slate-600 hover:border-brand-green'
                          }`}
                        >
                          {chip.label}
                        </button>
                      ))}
                    </div>
                  )}
                  <div className="no-scrollbar flex gap-2.5 overflow-x-auto pb-1">
                    {upsellProducts.map((p) => (
                      <div
                        key={p.id}
                        className="flex w-36 shrink-0 flex-col justify-between rounded-xl border border-brand-border bg-white p-2.5"
                      >
                        <div>
                          <p className="line-clamp-2 text-xs font-semibold text-brand-ink">
                            {pick(p.name_uz, p.name_ru)}
                          </p>
                          <p className="mt-1 text-[11px] font-bold text-slate-500 tabular-nums">
                            {formatSom(getEffectivePrice(p), locale)}
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => addItem(p, 1)}
                          className="mt-2 inline-flex min-h-[36px] w-full items-center justify-center gap-1 rounded-lg bg-brand-green-soft text-xs font-bold text-brand-green-hover transition-colors hover:bg-brand-green hover:text-white"
                        >
                          <Plus className="h-3.5 w-3.5" />
                          {locale === 'ru' ? 'Добавить' : "Qo'shish"}
                        </button>
                      </div>
                    ))}
                  </div>
                </section>
              )}
            </div>
          ) : (
            <form id="ym-checkout-form" onSubmit={handleSubmit} className="space-y-5" noValidate>
              {/* Day Selector Pills (Bugun / Ertaga) */}
              <section>
                <h3 className="mb-2 flex items-center gap-1.5 text-sm font-bold text-brand-ink">
                  <Calendar className="h-4 w-4 text-brand-green" />
                  <span>{locale === 'ru' ? 'День самовывоза' : 'Olib ketish kuni'}</span>
                </h3>
                <div className="grid grid-cols-2 gap-2">
                  {(
                    [
                      ['today', locale === 'ru' ? 'Сегодня' : 'Bugun'],
                      ['tomorrow', locale === 'ru' ? 'Завтра' : 'Ertaga'],
                    ] as const
                  ).map(([val, label]) => (
                    <button
                      key={val}
                      type="button"
                      onClick={() => setPickupDay(val)}
                      className={`min-h-[44px] rounded-xl border text-sm font-bold transition-all ${
                        pickupDay === val
                          ? 'border-brand-green bg-brand-green text-white shadow-sm'
                          : 'border-brand-border bg-white text-brand-ink hover:border-slate-300'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </section>

              {/* Pickup Slot Grid with live remaining capacity */}
              <section>
                <h3 className="mb-2 text-sm font-bold text-brand-ink">{t.cart.pickupSlotTitle}</h3>
                {slotsLoading ? (
                  <div className="grid grid-cols-2 gap-2">
                    {Array.from({ length: 4 }).map((_, i) => (
                      <div key={i} className="h-14 animate-pulse rounded-xl bg-slate-100" />
                    ))}
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2">
                    {slots.map((slot) => {
                      const active = selectedSlotId === slot.id;
                      const unavailable = slot.is_available === false;
                      const remaining =
                        typeof slot.max_orders === 'number' && typeof slot.current_orders === 'number'
                          ? Math.max(0, slot.max_orders - slot.current_orders)
                          : null;
                      return (
                        <button
                          key={slot.id}
                          type="button"
                          disabled={unavailable}
                          onClick={() => {
                            setSelectedSlotId(slot.id);
                            setFieldErrors((prev) => ({ ...prev, slot: undefined }));
                          }}
                          className={[
                            'min-h-[56px] rounded-xl border px-3 py-2 text-left transition-all',
                            active
                              ? 'border-brand-green bg-brand-green-soft text-brand-green-hover ring-1 ring-brand-green'
                              : 'border-brand-border bg-white text-brand-ink hover:border-slate-300',
                            unavailable ? 'cursor-not-allowed opacity-45' : '',
                          ].join(' ')}
                        >
                          <span className="flex items-center justify-between gap-1 text-xs font-bold leading-tight">
                            <span>{pick(slot.label_uz, slot.label_ru)}</span>
                            {slot.is_express && (
                              <Zap className="h-3.5 w-3.5 shrink-0 fill-brand-amber text-brand-amber" />
                            )}
                          </span>
                          {remaining !== null && (
                            <span
                              className={`mt-1 block text-[11px] font-semibold tabular-nums ${
                                unavailable
                                  ? 'text-red-600'
                                  : remaining <= 3
                                    ? 'text-amber-700'
                                    : 'text-slate-500'
                              }`}
                            >
                              {unavailable
                                ? locale === 'ru'
                                  ? 'Занято'
                                  : 'Band'
                                : locale === 'ru'
                                  ? `${remaining} мест осталось`
                                  : `${remaining} joy qoldi`}
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                )}
                {fieldErrors.slot && (
                  <p className="mt-1.5 text-xs font-medium text-brand-danger">{fieldErrors.slot}</p>
                )}
              </section>

              {/* Payment Method Pills (Honest Cash-at-Pickup Default) */}
              <section className="space-y-2">
                <h3 className="text-sm font-bold text-brand-ink">{t.cart.paymentTitle}</h3>
                <div className="grid grid-cols-3 gap-2">
                  {(
                    [
                      ['cash', locale === 'ru' ? 'Наличные' : 'Naqd', Banknote],
                      ['card', locale === 'ru' ? 'Карта' : 'Karta', CreditCard],
                      ['nasiya', locale === 'ru' ? 'Насие' : 'Nasiya', BookOpen],
                    ] as const
                  ).map(([val, label, Icon]) => {
                    const active = paymentMethod === val || (val === 'cash' && paymentMethod === 'pickup');
                    return (
                      <button
                        key={val}
                        type="button"
                        onClick={() => setPaymentMethod(val)}
                        className={`flex min-h-[60px] flex-col items-center justify-center gap-1 rounded-xl border p-2 text-xs font-bold transition-all ${
                          active
                            ? 'border-brand-green bg-brand-green-soft text-emerald-900 ring-1 ring-brand-green'
                            : 'border-brand-border bg-white text-brand-body hover:border-slate-300'
                        }`}
                      >
                        <Icon className="h-4 w-4 text-brand-green" />
                        <span>{label}</span>
                      </button>
                    );
                  })}
                </div>
                <p className="text-[11px] text-slate-500">
                  {paymentMethod === 'nasiya'
                    ? locale === 'ru'
                      ? 'Оформляется сотрудником при выдаче для одобренных клиентов.'
                      : "Olib ketishda admin tomonidan tasdiqlangan mijozlarga qarzga yoziladi."
                    : paymentMethod === 'card'
                      ? locale === 'ru'
                        ? 'Оплата картой через терминал в магазине при получении.'
                        : "Olib ketishda do'kondagi terminal orqali karta bilan to'lanadi."
                      : locale === 'ru'
                        ? 'Оплата наличными при получении заказа в магазине.'
                        : "Olib ketishda naqd to'lov (kassada to'lanadi)."}
                </p>
                {ONLINE_PAYMENTS_ENABLED && (
                  <button
                    type="button"
                    onClick={() => setPaymentMethod('online')}
                    className={`w-full min-h-[44px] rounded-xl border px-3 text-xs font-bold transition-all ${
                      paymentMethod === 'online'
                        ? 'border-brand-amber bg-brand-amber-soft text-amber-950'
                        : 'border-brand-border bg-white text-brand-body'
                    }`}
                  >
                    {t.cart.payOnline} (Click / Payme)
                  </button>
                )}
              </section>

              {/* Customer Info + Quick-note Chips */}
              <section className="space-y-3">
                <h3 className="text-sm font-bold text-brand-ink">{t.cart.customerInfoTitle}</h3>
                <div>
                  <label htmlFor="checkout-name" className="mb-1 block text-xs font-semibold text-brand-body">
                    {t.cart.nameLabel}
                  </label>
                  <input
                    id="checkout-name"
                    type="text"
                    required
                    value={customerName}
                    onChange={(e) => {
                      setCustomerName(e.target.value);
                      if (fieldErrors.name) setFieldErrors((prev) => ({ ...prev, name: undefined }));
                    }}
                    placeholder={t.cart.namePlaceholder}
                    className={`min-h-[44px] w-full rounded-xl border bg-white px-3.5 text-sm text-brand-ink focus:outline-none ${
                      fieldErrors.name ? 'border-brand-danger' : 'border-brand-border focus:border-brand-green'
                    }`}
                  />
                  {fieldErrors.name && (
                    <p className="mt-1 text-xs font-medium text-brand-danger">{fieldErrors.name}</p>
                  )}
                </div>

                <div>
                  <label htmlFor="checkout-phone" className="mb-1 block text-xs font-semibold text-brand-body">
                    {t.cart.phoneLabel}
                  </label>
                  <input
                    id="checkout-phone"
                    type="tel"
                    required
                    value={customerPhone}
                    onChange={(e) => {
                      setCustomerPhone(formatUzPhoneInput(e.target.value));
                      if (fieldErrors.phone) setFieldErrors((prev) => ({ ...prev, phone: undefined }));
                    }}
                    placeholder="+998 90 123 45 67"
                    className={`min-h-[44px] w-full rounded-xl border bg-white px-3.5 text-sm text-brand-ink tabular-nums focus:outline-none ${
                      fieldErrors.phone ? 'border-brand-danger' : 'border-brand-border focus:border-brand-green'
                    }`}
                  />
                  {fieldErrors.phone && (
                    <p className="mt-1 text-xs font-medium text-brand-danger">{fieldErrors.phone}</p>
                  )}
                </div>

                <div>
                  <label htmlFor="checkout-note" className="mb-1.5 block text-xs font-semibold text-brand-body">
                    {t.cart.noteLabel}
                  </label>
                  <div className="mb-2 flex flex-wrap gap-1.5">
                    {quickNotes.map((chip) => {
                      const active = note.includes(chip);
                      return (
                        <button
                          key={chip}
                          type="button"
                          onClick={() => toggleQuickNote(chip)}
                          className={`min-h-[34px] rounded-full border px-3 text-xs font-semibold transition-colors ${
                            active
                              ? 'border-brand-green bg-brand-green-soft text-emerald-900'
                              : 'border-brand-border bg-white text-slate-600 hover:bg-slate-50'
                          }`}
                        >
                          + {chip}
                        </button>
                      );
                    })}
                  </div>
                  <textarea
                    id="checkout-note"
                    rows={2}
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder={t.cart.notePlaceholder}
                    className="w-full rounded-xl border border-brand-border bg-white px-3.5 py-2.5 text-sm text-brand-ink focus:border-brand-green focus:outline-none"
                  />
                </div>
              </section>

              {/* Cashback toggle */}
              {user && cashbackBalance > 0 && (
                <label className="flex cursor-pointer items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-brand-green-soft p-3.5">
                  <div className="flex items-center gap-2.5">
                    <Sparkles className="h-5 w-5 shrink-0 text-brand-green" />
                    <div>
                      <p className="text-sm font-bold text-brand-ink">{t.cart.cashbackToggle}</p>
                      <p className="text-xs text-emerald-800 tabular-nums">
                        {t.cart.cashbackAvailable}: {formatSom(cashbackBalance, locale)}
                      </p>
                    </div>
                  </div>
                  <input
                    type="checkbox"
                    checked={useCashback}
                    onChange={(e) => setUseCashback(e.target.checked)}
                    className="h-5 w-5 rounded border-emerald-400 text-brand-green focus:ring-brand-green"
                  />
                </label>
              )}

              {formError && (
                <div
                  role="alert"
                  className="rounded-xl border border-red-200 bg-brand-danger-soft px-3.5 py-2.5 text-sm font-medium text-red-800"
                >
                  {formError}
                </div>
              )}
            </form>
          )}
        </div>
      )}
    </Drawer>
  );
};
