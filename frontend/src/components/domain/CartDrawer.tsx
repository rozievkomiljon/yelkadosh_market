import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  CheckCircle2,
  CreditCard,
  Info,
  ShoppingBag,
  Sparkles,
  Tag,
  Trash2,
  Wallet,
  Zap,
} from 'lucide-react';
import type { PaymentMethod } from '../../types';
import { useCart } from '../../lib/cart';
import { useAuth } from '../../lib/auth';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { api, ApiError } from '../../lib/api';
import {
  formatSom,
  generateIdempotencyKey,
  getEffectivePrice,
  normalizeCode,
} from '../../lib/format';
import { Button, Drawer } from '../ui';
import { ProductMedia } from './ProductMedia';
import { QtyStepper } from './QtyStepper';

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
    setQuantity,
    removeItem,
    setPromo,
    clearCart,
    getTotals,
  } = useCart();

  const [promoInput, setPromoInput] = useState(promo?.code || '');
  const [promoLoading, setPromoLoading] = useState(false);
  const [promoError, setPromoError] = useState<string | null>(null);
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [customerName, setCustomerName] = useState('');
  const [customerPhone, setCustomerPhone] = useState('+998 ');
  const [note, setNote] = useState('');
  const [paymentMethod, setPaymentMethod] = useState<PaymentMethod>('pickup');
  const [useCashback, setUseCashback] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ slot?: string; name?: string; phone?: string }>({});

  const { data: slots = [], isLoading: slotsLoading } = useQuery({
    queryKey: ['pickup-slots'],
    queryFn: () => api.getPickupSlots(),
    enabled: isOpen,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (user) {
      if (!customerName) setCustomerName(user.full_name || '');
      if (customerPhone === '+998 ' || !customerPhone) setCustomerPhone(user.phone || '+998 ');
    }
  }, [user, customerName, customerPhone]);

  useEffect(() => {
    if (slots.length > 0 && selectedSlotId === null) {
      const firstAvailable = slots.find((s) => s.is_available !== false) ?? slots[0];
      setSelectedSlotId(firstAvailable.id);
    }
  }, [slots, selectedSlotId]);

  const cashbackBalance = user?.cashback_balance ?? 0;
  const totals = useMemo(
    () => getTotals(useCashback, cashbackBalance),
    [getTotals, useCashback, cashbackBalance],
  );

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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (items.length === 0) return;

    const nextFieldErrors: { slot?: string; name?: string; phone?: string } = {};
    if (!selectedSlotId) nextFieldErrors.slot = t.cart.validationSlot;
    if (!customerName.trim()) nextFieldErrors.name = t.cart.validationName;
    const cleanPhone = customerPhone.replace(/\s+/g, '');
    if (cleanPhone.length < 9) nextFieldErrors.phone = t.cart.validationPhone;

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
          customer_name: customerName.trim(),
          customer_phone: cleanPhone,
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

  return (
    <Drawer
      open={isOpen}
      onClose={closeCart}
      title={t.cart.title}
      subtitle={`${totals.itemsCount} ${t.common.itemsCount}`}
      footer={
        items.length > 0 ? (
          <div className="space-y-3">
            <div className="space-y-1.5 text-sm">
              <div className="flex justify-between text-brand-body">
                <span>{t.cart.subtotal}</span>
                <span className="font-medium text-brand-ink tabular-nums">
                  {formatSom(totals.subtotal, locale)}
                </span>
              </div>
              {totals.promoDiscount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>
                    {t.cart.promoDiscount} ({promo?.code})
                  </span>
                  <span className="font-semibold tabular-nums">
                    -{formatSom(totals.promoDiscount, locale)}
                  </span>
                </div>
              )}
              {totals.cashbackUsed > 0 && (
                <div className="flex justify-between text-amber-700">
                  <span>{t.cart.cashbackDiscount}</span>
                  <span className="font-semibold tabular-nums">
                    -{formatSom(totals.cashbackUsed, locale)}
                  </span>
                </div>
              )}
              <div className="flex justify-between border-t border-brand-border pt-2 text-base font-extrabold text-brand-ink">
                <span>{t.cart.total}</span>
                <span className="tabular-nums">{formatSom(totals.total, locale)}</span>
              </div>
              {totals.estimatedCashback > 0 && (
                <div className="flex items-center justify-between rounded-xl bg-brand-green-soft px-3 py-1.5 text-xs font-semibold text-emerald-800">
                  <span className="inline-flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-brand-green" />
                    {t.cart.cashbackEarnPreview} (3%)
                  </span>
                  <span className="tabular-nums">+{formatSom(totals.estimatedCashback, locale)}</span>
                </div>
              )}
            </div>
            <Button
              type="submit"
              form="ym-checkout-form"
              variant="primary"
              size="lg"
              fullWidth
              isLoading={submitting}
            >
              {submitting ? t.cart.submitting : `${t.cart.submit} · ${formatSom(totals.total, locale)}`}
            </Button>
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
            className="mt-6"
            onClick={() => {
              closeCart();
              navigate('/catalog');
            }}
          >
            {t.cart.goToCatalog}
          </Button>
        </div>
      ) : (
        <form id="ym-checkout-form" onSubmit={handleSubmit} className="space-y-6" noValidate>
          {/* Cart Items */}
          <div className="space-y-3">
            {items.map(({ product, quantity }) => {
              const name = pick(product.name_uz, product.name_ru);
              const price = getEffectivePrice(product);
              return (
                <div
                  key={product.id}
                  className="flex gap-3 rounded-2xl border border-brand-border bg-white p-3"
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
                        <p className="mt-0.5 text-[11px] text-slate-500 tabular-nums">
                          {formatSom(price, locale)}
                          {product.unit_label ? ` / ${product.unit_label}` : ''}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeItem(product.id)}
                        aria-label={t.common.remove}
                        className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-400 hover:bg-red-50 hover:text-brand-danger"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    <div className="mt-2 flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-brand-ink tabular-nums">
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

          {/* Promo code */}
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
                className="mt-2.5 inline-flex min-h-[32px] items-center gap-1.5 rounded-full border border-dashed border-amber-400 bg-brand-amber-soft px-3 text-xs font-bold text-amber-900 transition-colors hover:bg-amber-100"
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

          {/* Pickup slots */}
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
                  const hasCapacity = typeof slot.max_orders === 'number' && typeof slot.current_orders === 'number';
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
                        'min-h-[52px] rounded-xl border px-3 py-2 text-left transition-all',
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
                      {hasCapacity && (
                        <span className="mt-1 block text-[11px] font-medium text-slate-500 tabular-nums">
                          {unavailable
                            ? t.cart.slotFull
                            : `${slot.current_orders}/${slot.max_orders} ${t.cart.slotCapacity}`}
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

          {/* Customer Info */}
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
                  fieldErrors.name
                    ? 'border-brand-danger focus:border-brand-danger'
                    : 'border-brand-border focus:border-brand-green'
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
                  setCustomerPhone(e.target.value);
                  if (fieldErrors.phone) setFieldErrors((prev) => ({ ...prev, phone: undefined }));
                }}
                placeholder={t.cart.phonePlaceholder}
                className={`min-h-[44px] w-full rounded-xl border bg-white px-3.5 text-sm text-brand-ink tabular-nums focus:outline-none ${
                  fieldErrors.phone
                    ? 'border-brand-danger focus:border-brand-danger'
                    : 'border-brand-border focus:border-brand-green'
                }`}
              />
              {fieldErrors.phone && (
                <p className="mt-1 text-xs font-medium text-brand-danger">{fieldErrors.phone}</p>
              )}
            </div>
            <div>
              <label htmlFor="checkout-note" className="mb-1 block text-xs font-semibold text-brand-body">
                {t.cart.noteLabel}
              </label>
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

          {/* Payment toggle */}
          <section className="space-y-2.5">
            <h3 className="text-sm font-bold text-brand-ink">{t.cart.paymentTitle}</h3>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setPaymentMethod('pickup')}
                className={[
                  'min-h-[56px] rounded-xl border p-3 text-left transition-all',
                  paymentMethod === 'pickup'
                    ? 'border-brand-green bg-brand-green-soft ring-1 ring-brand-green'
                    : 'border-brand-border bg-white hover:border-slate-300',
                ].join(' ')}
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-brand-ink">
                  <Wallet className="h-4 w-4 text-brand-green" />
                  <span>{t.cart.payAtPickup}</span>
                </div>
                <p className="mt-1 text-[11px] leading-tight text-brand-body">
                  {t.cart.payAtPickupDesc}
                </p>
              </button>
              <button
                type="button"
                onClick={() => setPaymentMethod('online')}
                className={[
                  'min-h-[56px] rounded-xl border p-3 text-left transition-all',
                  paymentMethod === 'online'
                    ? 'border-brand-amber bg-brand-amber-soft ring-1 ring-brand-amber'
                    : 'border-brand-border bg-white hover:border-slate-300',
                ].join(' ')}
              >
                <div className="flex items-center gap-1.5 text-xs font-bold text-brand-ink">
                  <CreditCard className="h-4 w-4 text-brand-amber" />
                  <span>{t.cart.payOnline}</span>
                </div>
                <p className="mt-1 text-[11px] leading-tight text-brand-body">{t.cart.payOnlineDesc}</p>
              </button>
            </div>
            {paymentMethod === 'online' && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-brand-amber-soft p-3 text-xs leading-relaxed text-amber-950">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                <span>{t.cart.onlinePreviewNote}</span>
              </div>
            )}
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
    </Drawer>
  );
};
