import React from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Copy,
  CreditCard,
  Phone,
  RefreshCw,
  Send,
  Sparkles,
  User,
} from 'lucide-react';
import { api, ApiError, ONLINE_PAYMENTS_ENABLED } from '../lib/api';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { useCart } from '../lib/cart';
import { useToast } from '../lib/toast';
import {
  formatDateTimeUz,
  formatDateUz,
  formatSom,
  formatTimeOnly,
  getPaymentMethodLabel,
  getPickupCountdown,
} from '../lib/format';
import { Badge, Button, QrCard, Skeleton, StatusStepper } from '../components/ui';

export const OrderTrackingPage: React.FC = () => {
  const { code = '' } = useParams<{ code: string }>();
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');
  const { locale, t, pick } = useI18n();
  const { loadReorderItems } = useCart();
  const { showToast } = useToast();
  const botUsername = import.meta.env.VITE_BOT_USERNAME || 'yelkadosh_market_bot';

  const {
    data: order,
    isLoading,
    isFetching,
    isError,
    error,
    dataUpdatedAt,
    refetch,
  } = useQuery({
    queryKey: ['order', code, token],
    queryFn: () => api.getOrder(code, token),
    enabled: Boolean(code),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (status && ['received', 'preparing', 'ready'].includes(status)) {
        return 5000;
      }
      return false;
    },
  });

  usePageMeta(
    order
      ? `${t.seo.orderTitle} ${order.code} — ${t.brand.name}`
      : `${t.seo.orderTitle} — ${t.brand.name}`,
    t.seo.orderDescription,
  );

  const reorderMutation = useMutation({
    mutationFn: () => api.reorder(code),
    onSuccess: (res) => {
      if (res.items && res.items.length > 0) {
        loadReorderItems(res.items);
        showToast(
          res.warnings.length > 0 ? t.cart.reorderPartial : t.cart.reordered,
          res.warnings.length > 0 ? 'warning' : 'success',
        );
      } else {
        showToast(t.common.empty, 'warning');
      }
    },
    onError: (err) => {
      showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error');
    },
  });

  const handleCopyCode = async (displayCode: string) => {
    try {
      await navigator.clipboard.writeText(displayCode);
    } catch {
      // Ignore clipboard failures
    }
    showToast(t.orders.codeCopied, 'success');
  };

  if (isLoading) {
    return (
      <div className="mx-auto max-w-5xl space-y-5 px-4 py-8 sm:px-6 lg:px-8">
        <Skeleton className="h-10 w-56" />
        <Skeleton className="h-32 w-full rounded-2xl" />
        <div className="grid grid-cols-1 gap-6 md:grid-cols-12">
          <Skeleton className="h-80 rounded-2xl md:col-span-5" />
          <Skeleton className="h-80 rounded-2xl md:col-span-7" />
        </div>
      </div>
    );
  }

  if (isError || !order) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h1 className="font-display text-2xl font-extrabold text-brand-ink">{t.orders.notFound}</h1>
        <p className="mt-2 text-sm text-brand-body">
          {error instanceof ApiError ? error.message : t.orders.notFoundDesc}
        </p>
        <Link to="/catalog" className="mt-6 inline-block">
          <Button leftIcon={<ArrowLeft className="h-4 w-4" />}>{t.nav.catalog}</Button>
        </Link>
      </div>
    );
  }

  const isActive = ['received', 'preparing', 'ready'].includes(order.status);
  const displayCode = order.code.startsWith('#') ? order.code : `#${order.code}`;
  const cleanCode = order.code.replace(/^#/, '');
  const qrValue = order.qr_payload || `YM-ORDER:${cleanCode}${token ? `:${token}` : ''}`;
  const telegramUrl =
    order.telegram_deeplink ||
    `https://t.me/${botUsername.replace(/^@/, '')}?start=order_${encodeURIComponent(cleanCode)}`;
  const slotLabel = order.pickup_slot
    ? pick(order.pickup_slot.label_uz, order.pickup_slot.label_ru)
    : pick(order.pickup_slot_label_uz, order.pickup_slot_label_ru) || '—';
  const payMeta = getPaymentMethodLabel(order.payment_method, locale);
  const countdown = isActive
    ? getPickupCountdown(order.pickup_date, order.pickup_end_time, locale)
    : null;

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-brand-body">
            {t.orders.title}
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-2.5">
            <h1 className="font-mono text-2xl font-extrabold text-brand-ink tabular-nums sm:text-3xl">
              {displayCode}
            </h1>
            <button
              type="button"
              onClick={() => void handleCopyCode(displayCode)}
              aria-label={t.common.copy}
              className="touch-target inline-flex h-10 w-10 items-center justify-center rounded-xl border border-brand-border bg-white text-slate-500 transition-colors hover:border-brand-green hover:text-brand-green-hover"
            >
              <Copy className="h-4 w-4" />
            </button>
            {isActive && (
              <Badge
                variant="success"
                icon={<span className="h-2 w-2 rounded-full bg-brand-green animate-pulse" />}
              >
                {t.orders.livePolling}
              </Badge>
            )}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500 tabular-nums">
            <span>{formatDateTimeUz(order.created_at, locale)}</span>
            {dataUpdatedAt > 0 && (
              <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                {t.orders.lastUpdated}: {formatTimeOnly(dataUpdatedAt)}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="ghost"
            size="sm"
            isLoading={isFetching && !isLoading}
            onClick={() => void refetch()}
            leftIcon={<RefreshCw className="h-4 w-4" />}
          >
            {t.orders.refreshNow}
          </Button>
          <Button
            variant="outline"
            isLoading={reorderMutation.isPending}
            onClick={() => reorderMutation.mutate()}
            leftIcon={<RefreshCw className="h-4 w-4" />}
          >
            {t.orders.reorder}
          </Button>
          <a href={telegramUrl} target="_blank" rel="noreferrer">
            <Button variant="dark" leftIcon={<Send className="h-4 w-4 text-brand-amber" />}>
              {t.orders.telegramCta}
            </Button>
          </a>
        </div>
      </div>

      {/* Telegram subscription status */}
      {order.telegram_subscribed && (
        <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-brand-green-soft px-4 py-2.5 text-xs font-semibold text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-brand-green" />
          <span>{t.orders.telegramSubscribed}</span>
        </div>
      )}

      {/* Live Status Stepper */}
      <div className="rounded-3xl border border-brand-border bg-white p-5 shadow-card sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-brand-green-soft px-4 py-3">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wide text-emerald-800">
              {locale === 'ru' ? 'Время самовывоза' : 'Olib ketish vaqti'}
            </p>
            <p className="mt-0.5 font-display text-lg font-extrabold text-brand-ink tabular-nums">
              {order.pickup_date ? `${formatDateUz(order.pickup_date, locale)} · ` : ''}
              {order.pickup_start_time && order.pickup_end_time
                ? `${order.pickup_start_time}–${order.pickup_end_time}`
                : slotLabel}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {countdown && (
              <Badge
                variant={countdown.urgency === 'overdue' ? 'warning' : 'success'}
                className="tabular-nums"
              >
                {countdown.label}
              </Badge>
            )}
            <Badge variant={payMeta.tone}>{payMeta.full}</Badge>
          </div>
        </div>
        <StatusStepper status={order.status} cancelReason={order.cancel_reason} />
      </div>

      {/* Main Content */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-12">
        <div className="space-y-4 md:col-span-5">
          <QrCard
            value={qrValue}
            code={displayCode}
            title={t.orders.qrTitle}
            subtitle={t.orders.qrSubtitle}
            size={184}
          />

          <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card space-y-3">
            <h2 className="font-display text-sm font-bold text-brand-ink">{t.orders.pickupInfo}</h2>
            <div className="space-y-2.5 text-sm text-brand-body">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5">
                  <User className="h-4 w-4 text-slate-400" />
                  {t.orders.customer}
                </span>
                <span className="font-semibold text-brand-ink">{order.customer_name}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5">
                  <Phone className="h-4 w-4 text-slate-400" />
                  {t.orders.phone}
                </span>
                <span className="font-semibold text-brand-ink tabular-nums">
                  {order.customer_phone}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-4 w-4 text-slate-400" />
                  {t.orders.slot}
                </span>
                <span className="font-semibold text-brand-green-hover">{slotLabel}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5">
                  <CreditCard className="h-4 w-4 text-slate-400" />
                  {t.orders.payment}
                </span>
                <span className="font-semibold text-brand-ink">{payMeta.full}</span>
              </div>
              {ONLINE_PAYMENTS_ENABLED &&
                order.payment_method === 'online' &&
                order.payment_status !== 'paid' &&
                order.status !== 'cancelled' && (
                  <Button
                    size="sm"
                    className="w-full"
                    leftIcon={<CreditCard className="h-4 w-4" />}
                    onClick={() => {
                      void api
                        .initiateOrderPayment(order.code, { tracking_token: order.tracking_token })
                        .then((res) => {
                          if (res.checkout_url.startsWith('http')) {
                            window.open(res.checkout_url, '_blank', 'noreferrer');
                          } else {
                            showToast(`To'lov (${res.provider}): ${res.checkout_url}`, 'info');
                          }
                        })
                        .catch((err) =>
                          showToast(
                            err instanceof Error ? err.message : 'To‘lov provayderi sozlanmagan',
                            'error',
                          ),
                        );
                    }}
                  >
                    {locale === 'ru' ? 'Оплатить онлайн' : "Onlayn to'lash"}
                  </Button>
                )}
              {order.note && (
                <div className="rounded-xl bg-brand-surface p-3 text-xs text-brand-body">
                  <strong className="text-brand-ink">{t.orders.note}:</strong> {order.note}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Order items */}
        <div className="flex flex-col rounded-2xl border border-brand-border bg-white p-5 shadow-card md:col-span-7">
          <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
            {t.orders.itemsTitle}
          </h2>
          <div className="divide-y divide-brand-border">
            {order.items.map((item, idx) => (
              <div key={item.id ?? `${item.product_id}-${idx}`} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-brand-ink">
                    {pick(item.product_name_uz, item.product_name_ru)}
                  </p>
                  <p className="text-xs text-brand-body tabular-nums">
                    {formatSom(item.unit_price, locale)} × {item.quantity}
                    {item.unit_label ? ` (${item.unit_label})` : ''}
                  </p>
                </div>
                <span className="shrink-0 text-sm font-bold text-brand-ink tabular-nums">
                  {formatSom(item.line_total, locale)}
                </span>
              </div>
            ))}
          </div>

          <div className="mt-auto space-y-2 border-t border-brand-border pt-4 text-sm">
            <div className="flex justify-between text-brand-body">
              <span>{t.cart.subtotal}</span>
              <span className="tabular-nums">{formatSom(order.subtotal, locale)}</span>
            </div>
            {order.discount_amount > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>
                  {t.cart.promoDiscount}
                  {order.promo_code ? ` (${order.promo_code})` : ''}
                </span>
                <span className="font-semibold tabular-nums">
                  -{formatSom(order.discount_amount, locale)}
                </span>
              </div>
            )}
            {order.cashback_used > 0 && (
              <div className="flex justify-between text-amber-700">
                <span>{t.cart.cashbackDiscount}</span>
                <span className="font-semibold tabular-nums">
                  -{formatSom(order.cashback_used, locale)}
                </span>
              </div>
            )}
            <div className="flex justify-between border-t border-brand-border pt-3 text-lg font-extrabold text-brand-ink">
              <span>{t.cart.total}</span>
              <span className="tabular-nums">{formatSom(order.total, locale)}</span>
            </div>
            {typeof order.cashback_earned === 'number' && order.cashback_earned > 0 && (
              <div className="flex items-center justify-between rounded-xl bg-brand-green-soft px-3 py-2 text-xs font-semibold text-emerald-800">
                <span className="inline-flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-brand-green" />
                  {t.orders.cashbackEarned}
                </span>
                <span className="tabular-nums">+{formatSom(order.cashback_earned, locale)}</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
