import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Clock,
  Heart,
  History,
  LogOut,
  RefreshCw,
  Send,
  Settings,
  Sparkles,
  User as UserIcon,
} from 'lucide-react';
import type { Order, Product } from '../types';
import { useAuth } from '../lib/auth';
import { useCart } from '../lib/cart';
import { useI18n } from '../i18n';
import { useToast } from '../lib/toast';
import { api, ApiError } from '../lib/api';
import { formatDateTimeUz, formatSom } from '../lib/format';
import { Badge, Button, QrCard, Skeleton } from '../components/ui';
import { LanguageSwitcher, ProductCard } from '../components/domain';

type ProfileTab = 'active' | 'history' | 'favorites' | 'settings';

export const ProfilePage: React.FC = () => {
  const { user, isAuthenticated, isLoading: authLoading, openAuthModal, logout, refreshMe } = useAuth();
  const { locale, t } = useI18n();
  const { loadReorderItems } = useCart();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const botUsername = import.meta.env.VITE_BOT_USERNAME || 'yelkadosh_market_bot';

  const [tab, setTab] = useState<ProfileTab>('active');
  const [nameInput, setNameInput] = useState(user?.full_name || '');

  const { data: orders = [], isLoading: ordersLoading } = useQuery({
    queryKey: ['my-orders'],
    queryFn: () => api.getMyOrders(),
    enabled: isAuthenticated,
  });

  const { data: cashback } = useQuery({
    queryKey: ['my-cashback'],
    queryFn: () => api.getCashback(),
    enabled: isAuthenticated,
  });

  const { data: favorites = [], isLoading: favLoading } = useQuery({
    queryKey: ['favorites'],
    queryFn: () => api.getFavorites(),
    enabled: isAuthenticated,
  });

  const reorderMutation = useMutation({
    mutationFn: (code: string) => api.reorder(code),
    onSuccess: (res) => {
      if (res.items && res.items.length > 0) {
        loadReorderItems(res.items);
        showToast(t.cart.reordered, 'success');
      } else {
        showToast(t.common.empty, 'warning');
      }
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const removeFavMutation = useMutation({
    mutationFn: (product: Product) => api.removeFavorite(product.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['favorites'] });
      showToast(t.product.favoriteRemove, 'info');
    },
  });

  const updateProfileMutation = useMutation({
    mutationFn: () => api.updateMe({ full_name: nameInput.trim(), preferred_language: locale }),
    onSuccess: () => {
      void refreshMe();
      showToast(t.profile.profileUpdated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  if (authLoading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10">
        <Skeleton className="h-48 w-full rounded-3xl" />
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return (
      <div className="mx-auto max-w-md px-4 py-16 text-center">
        <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
          <UserIcon className="h-8 w-8" />
        </div>
        <h1 className="font-display text-2xl font-extrabold text-brand-ink">
          {t.profile.loginPromptTitle}
        </h1>
        <p className="mt-2 text-sm text-brand-body">{t.profile.loginPromptDesc}</p>
        <Button size="lg" className="mt-6" onClick={openAuthModal}>
          {t.nav.login}
        </Button>
      </div>
    );
  }

  const activeOrders = orders.filter((o) => ['pending', 'preparing', 'ready'].includes(o.status));
  const historyOrders = orders.filter((o) => ['completed', 'cancelled'].includes(o.status));
  const balance = cashback?.balance ?? user.cashback_balance ?? 0;
  const loyaltyCode = cashback?.loyalty_code || user.loyalty_code || `YM-VIP-${user.id}`;

  const statusBadgeVariant = (status: Order['status']) => {
    if (status === 'ready' || status === 'completed') return 'success';
    if (status === 'preparing') return 'warning';
    if (status === 'cancelled') return 'danger';
    return 'info';
  };

  const statusLabel = (status: Order['status']) => {
    if (status === 'pending') return t.orders.stepPending;
    if (status === 'preparing') return t.orders.stepPreparing;
    if (status === 'ready') return t.orders.stepReady;
    if (status === 'completed') return t.orders.stepCompleted;
    return t.orders.cancelledTitle;
  };

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6 lg:px-8">
      {/* Top profile + Loyalty QR Card */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="flex flex-col justify-between rounded-3xl border border-brand-border bg-white p-6 shadow-card lg:col-span-7">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-brand-green-hover">
                {t.profile.title}
              </p>
              <h1 className="mt-1 font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
                {user.full_name || user.phone}
              </h1>
              <p className="mt-1 text-sm text-brand-body tabular-nums">{user.phone}</p>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void logout()}
              leftIcon={<LogOut className="h-4 w-4" />}
            >
              {t.nav.logout}
            </Button>
          </div>

          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="rounded-2xl border border-emerald-200 bg-brand-green-soft p-4">
              <p className="text-xs font-semibold text-emerald-800">{t.profile.cashbackBalance}</p>
              <p className="mt-1 font-display text-xl font-extrabold text-brand-ink tabular-nums">
                {formatSom(balance, locale)}
              </p>
            </div>
            <div className="rounded-2xl border border-brand-border bg-brand-surface p-4">
              <p className="text-xs font-semibold text-slate-600">{t.profile.tabActive}</p>
              <p className="mt-1 font-display text-xl font-extrabold text-brand-ink tabular-nums">
                {activeOrders.length}
              </p>
            </div>
            <div className="col-span-2 rounded-2xl border border-brand-border bg-brand-surface p-4 sm:col-span-1">
              <p className="text-xs font-semibold text-slate-600">{t.profile.tabFavorites}</p>
              <p className="mt-1 font-display text-xl font-extrabold text-brand-ink tabular-nums">
                {favorites.length}
              </p>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5">
          <QrCard
            variant="dark"
            value={`YM-LOYALTY:${loyaltyCode}`}
            code={loyaltyCode}
            title={t.profile.loyaltyTitle}
            subtitle={`${t.profile.cashbackBalance}: ${formatSom(balance, locale)}`}
            badge={
              <Badge
                variant="discount"
                icon={<Sparkles className="h-3 w-3" />}
              >
                {cashback?.tier || t.profile.loyaltyTier}
              </Badge>
            }
            size={136}
          />
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
        {[
          { id: 'active' as const, label: t.profile.tabActive, icon: <Clock className="h-4 w-4" /> },
          { id: 'history' as const, label: t.profile.tabHistory, icon: <History className="h-4 w-4" /> },
          { id: 'favorites' as const, label: t.profile.tabFavorites, icon: <Heart className="h-4 w-4" /> },
          { id: 'settings' as const, label: t.profile.tabSettings, icon: <Settings className="h-4 w-4" /> },
        ].map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={[
              'inline-flex min-h-[44px] shrink-0 items-center gap-2 rounded-pill border px-4 text-sm font-semibold transition-colors',
              tab === item.id
                ? 'border-brand-ink bg-brand-ink text-white shadow-sm'
                : 'border-brand-border bg-white text-brand-body hover:border-slate-300 hover:text-brand-ink',
            ].join(' ')}
          >
            {item.icon}
            <span>{item.label}</span>
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {(tab === 'active' || tab === 'history') && (
        <div className="space-y-3">
          {ordersLoading ? (
            <Skeleton className="h-32 w-full rounded-2xl" />
          ) : (tab === 'active' ? activeOrders : historyOrders).length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-brand-body">
              {tab === 'active' ? t.profile.noActiveOrders : t.profile.noHistoryOrders}
            </div>
          ) : (
            (tab === 'active' ? activeOrders : historyOrders).map((order) => {
              const displayCode = order.code.startsWith('#') ? order.code : `#${order.code}`;
              const cleanCode = order.code.replace(/^#/, '');
              const tokenQs = order.tracking_token
                ? `?token=${encodeURIComponent(order.tracking_token)}`
                : '';
              return (
                <div
                  key={order.code}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-brand-border bg-white p-5 shadow-card"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <Link
                        to={`/orders/${encodeURIComponent(cleanCode)}${tokenQs}`}
                        className="font-mono text-base font-extrabold text-brand-ink hover:text-brand-green-hover tabular-nums"
                      >
                        {displayCode}
                      </Link>
                      <Badge variant={statusBadgeVariant(order.status)}>
                        {statusLabel(order.status)}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-brand-body tabular-nums">
                      {formatDateTimeUz(order.created_at, locale)} · {order.items.length}{' '}
                      {t.common.itemsCount}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <span className="font-display text-lg font-extrabold text-brand-ink tabular-nums">
                      {formatSom(order.total, locale)}
                    </span>
                    <Button
                      variant="outline"
                      size="sm"
                      isLoading={reorderMutation.isPending}
                      onClick={() => reorderMutation.mutate(order.code)}
                      leftIcon={<RefreshCw className="h-4 w-4" />}
                    >
                      {t.profile.reorderBtn}
                    </Button>
                    <Link to={`/orders/${encodeURIComponent(cleanCode)}${tokenQs}`}>
                      <Button variant="secondary" size="sm">
                        {t.orders.title}
                      </Button>
                    </Link>
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {tab === 'favorites' && (
        <div>
          {favLoading ? (
            <Skeleton className="h-64 w-full rounded-2xl" />
          ) : favorites.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-brand-body">
              {t.profile.noFavorites}
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3.5 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
              {favorites.map((product) => (
                <ProductCard
                  key={product.id}
                  product={product}
                  isFavorite
                  onToggleFavorite={(p) => removeFavMutation.mutate(p)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'settings' && (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-brand-border bg-white p-6 shadow-card space-y-4">
            <h2 className="font-display text-base font-bold text-brand-ink">
              {t.profile.editProfile}
            </h2>
            <div>
              <label htmlFor="profile-name" className="mb-1 block text-xs font-semibold text-brand-body">
                {t.auth.fullNameLabel}
              </label>
              <input
                id="profile-name"
                type="text"
                value={nameInput}
                onChange={(e) => setNameInput(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3.5 text-sm text-brand-ink focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold text-brand-body">{t.profile.languageTitle}</p>
              <LanguageSwitcher />
            </div>
            <Button
              isLoading={updateProfileMutation.isPending}
              onClick={() => updateProfileMutation.mutate()}
            >
              {t.common.save}
            </Button>
          </div>

          <div className="rounded-2xl border border-brand-border bg-brand-ink p-6 text-white shadow-card space-y-4">
            <h2 className="font-display text-base font-bold">{t.profile.telegramTitle}</h2>
            <p className="text-sm leading-relaxed text-slate-300">
              {user.telegram_id
                ? `${t.profile.telegramLinked}: ${user.telegram_username ? `@${user.telegram_username}` : user.telegram_id}`
                : t.profile.telegramNotLinked}
            </p>
            <a
              href={`https://t.me/${botUsername.replace(/^@/, '')}`}
              target="_blank"
              rel="noreferrer"
              className="inline-block"
            >
              <Button variant="amber" leftIcon={<Send className="h-4 w-4" />}>
                {t.home.tgCta}
              </Button>
            </a>
          </div>
        </div>
      )}
    </div>
  );
};
