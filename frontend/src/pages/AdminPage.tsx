import React, { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Clock,
  Gift,
  Image as ImageIcon,
  Inbox,
  Kanban,
  Package,
  Phone,
  RefreshCw,
  Search,
  ShieldAlert,
  Timer,
  TrendingUp,
  X,
  XCircle,
  Zap,
} from 'lucide-react';
import type { AlertItem, Order, OrderStatus } from '../types';
import { useAuth } from '../lib/auth';
import { useI18n } from '../i18n';
import { useToast } from '../lib/toast';
import { api, ApiError } from '../lib/api';
import {
  formatDateTimeUz,
  formatDateUz,
  formatElapsedMinutes,
  formatNumberSpaces,
  formatSom,
  formatTimeOnly,
  getLocalIsoDate,
  getPaymentMethodLabel,
  getPickupCountdown,
  getQuickDiscountPreview,
} from '../lib/format';
import { usePageMeta } from '../lib/seo';
import { Badge, Button, Modal, Skeleton } from '../components/ui';
import { ProcurementTab } from '../components/admin/ProcurementTab';
import { NasiyaTab } from '../components/admin/NasiyaTab';
import { FinancePnlPanel } from '../components/admin/FinancePnlPanel';
import { BannersTab } from '../components/admin/BannersTab';
import { BundlesTab } from '../components/admin/BundlesTab';
import { RequestsTab } from '../components/admin/RequestsTab';

type AdminTab = 'kanban' | 'procurement' | 'nasiya' | 'banners' | 'bundles' | 'requests' | 'dashboard';
type AlertFilter = 'all' | 'expiry' | 'stock';
type OrderQuickFilter = 'all' | 'today' | 'tomorrow' | 'ready' | 'cash' | 'nasiya';

const KANBAN_COLUMNS: Array<{
  status: Exclude<OrderStatus, 'cancelled'>;
  nextStatus?: OrderStatus;
}> = [
  { status: 'received', nextStatus: 'preparing' },
  { status: 'preparing', nextStatus: 'ready' },
  { status: 'ready', nextStatus: 'completed' },
  { status: 'completed' },
];

function summarizeAuditDiff(obj?: Record<string, unknown> | null): string {
  if (!obj) return '';
  const entries = Object.entries(obj).slice(0, 3);
  return entries
    .map(([key, value]) => {
      if (value === null || value === undefined) return `${key}: —`;
      if (typeof value === 'object') return `${key}: …`;
      return `${key}: ${String(value)}`;
    })
    .join(' · ');
}

export const AdminPage: React.FC = () => {
  const { isAuthenticated, isStaff, isOwner, isLoading: authLoading, openAuthModal } = useAuth();
  const { locale, t, pick } = useI18n();
  usePageMeta(`${t.seo.adminTitle} — ${t.brand.name}`);
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<AdminTab>('kanban');
  const [searchQuery, setSearchQuery] = useState('');
  const [slotFilter, setSlotFilter] = useState('all');
  const [quickFilter, setQuickFilter] = useState<OrderQuickFilter>('all');
  const [alertFilter, setAlertFilter] = useState<AlertFilter>('all');
  const [cancelOrder, setCancelOrder] = useState<Order | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [discountItem, setDiscountItem] = useState<AlertItem | null>(null);
  const [discountReason, setDiscountReason] = useState(t.admin.quickDiscountDefaultReason);
  const [handoverOrder, setHandoverOrder] = useState<Order | null>(null);
  const [settlementMethod, setSettlementMethod] = useState<'cash' | 'card' | 'nasiya'>('cash');
  const [handoverAccountId, setHandoverAccountId] = useState<string>('');
  const [handoverPin, setHandoverPin] = useState('');
  const [handoverNote, setHandoverNote] = useState('');
  const [transitioningCode, setTransitioningCode] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 30_000);
    return () => window.clearInterval(id);
  }, []);

  const {
    data: orders = [],
    isLoading: ordersLoading,
    isFetching: ordersFetching,
    dataUpdatedAt: ordersUpdatedAt,
    refetch: refetchOrders,
  } = useQuery({
    queryKey: ['admin-orders'],
    queryFn: () => api.getAdminOrders(),
    enabled: isStaff,
    refetchInterval: 10_000,
  });

  const { data: dashboard, isLoading: dashLoading } = useQuery({
    queryKey: ['admin-dashboard'],
    queryFn: () => api.getAdminDashboard(),
    enabled: isOwner && tab === 'dashboard',
  });

  const { data: alerts } = useQuery({
    queryKey: ['admin-alerts'],
    queryFn: () => api.getAdminAlerts(),
    enabled: isStaff && tab === 'dashboard',
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['admin-audit-logs'],
    queryFn: () => api.getAuditLogs({ limit: 20 }),
    enabled: isOwner && tab === 'dashboard',
  });

  const { data: handoverAccounts = [] } = useQuery({
    queryKey: ['handover-nasiya-accounts'],
    queryFn: () => api.getNasiyaAccounts(),
    enabled: isStaff && Boolean(handoverOrder) && settlementMethod === 'nasiya',
  });

  const selectedHandoverAccount =
    handoverAccounts.find((a) => String(a.id) === handoverAccountId) || null;

  const transitionMutation = useMutation({
    mutationFn: ({
      code,
      targetStatus,
      reason,
      settlement,
    }: {
      code: string;
      targetStatus: OrderStatus;
      reason?: string;
      settlement?: { settlement_method: 'cash' | 'card' | 'nasiya'; credit_account_id?: number; owner_pin?: string };
    }) => {
      setTransitioningCode(code);
      return api.transitionOrder(code, targetStatus, reason, settlement);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-orders'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-dashboard'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts-summary'] });
      setCancelOrder(null);
      setCancelReason('');
      setHandoverOrder(null);
      setHandoverPin('');
      setHandoverNote('');
      showToast(t.admin.statusUpdated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
    onSettled: () => setTransitioningCode(null),
  });

  const discountMutation = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      api.quickDiscount(id, 25, reason),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-alerts'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-dashboard'] });
      void queryClient.invalidateQueries({ queryKey: ['products'] });
      setDiscountItem(null);
      showToast(t.admin.quickDiscountApplied, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const availableSlots = useMemo(() => {
    const map = new Map<string, string>();
    for (const order of orders) {
      const label = order.pickup_slot
        ? pick(order.pickup_slot.label_uz, order.pickup_slot.label_ru)
        : pick(order.pickup_slot_label_uz, order.pickup_slot_label_ru);
      if (label && !map.has(label)) {
        map.set(label, label);
      }
    }
    return Array.from(map.values());
  }, [orders, pick]);

  const filteredOrders = useMemo(() => {
    const q = searchQuery.trim().toLowerCase().replace(/^#/, '');
    const todayIso = getLocalIsoDate(0);
    const tomorrowIso = getLocalIsoDate(1);
    const list = orders.filter((order) => {
      const slotLabel = order.pickup_slot
        ? pick(order.pickup_slot.label_uz, order.pickup_slot.label_ru)
        : pick(order.pickup_slot_label_uz, order.pickup_slot_label_ru) || '';
      if (slotFilter !== 'all' && slotLabel !== slotFilter) return false;
      const effDate = order.pickup_date || (order.created_at ? order.created_at.slice(0, 10) : '');
      if (quickFilter === 'today' && effDate !== todayIso) return false;
      if (quickFilter === 'tomorrow' && effDate !== tomorrowIso) return false;
      if (quickFilter === 'ready' && order.status !== 'ready') return false;
      if (quickFilter === 'cash' && order.payment_method !== 'cash' && order.payment_method !== 'pickup') return false;
      if (quickFilter === 'nasiya' && order.payment_method !== 'nasiya') return false;
      if (!q) return true;
      return (
        order.code.toLowerCase().replace(/^#/, '').includes(q) ||
        order.customer_name.toLowerCase().includes(q) ||
        order.customer_phone.toLowerCase().includes(q)
      );
    });
    // Sort active bags by earliest upcoming pickup date + start time first
    return [...list].sort((a, b) => {
      const aDone = a.status === 'completed' || a.status === 'cancelled' ? 1 : 0;
      const bDone = b.status === 'completed' || b.status === 'cancelled' ? 1 : 0;
      if (aDone !== bDone) return aDone - bDone;
      const aKey = `${a.pickup_date || '9999-99-99'}T${a.pickup_start_time || '23:59'}`;
      const bKey = `${b.pickup_date || '9999-99-99'}T${b.pickup_start_time || '23:59'}`;
      return aKey.localeCompare(bKey);
    });
  }, [orders, searchQuery, slotFilter, quickFilter, pick]);

  const kanbanStats = useMemo(() => {
    const active = orders.filter((o) =>
      ['received', 'preparing', 'ready'].includes(o.status),
    );
    const express = active.filter((o) => {
      const label = (
        o.pickup_slot?.label_uz ||
        o.pickup_slot_label_uz ||
        ''
      ).toLowerCase();
      return Boolean(o.pickup_slot?.is_express || label.includes('tezkor'));
    });
    const ready = orders.filter((o) => o.status === 'ready');
    return {
      activeCount: active.length,
      expressCount: express.length,
      readyCount: ready.length,
    };
  }, [orders]);

  const alertRows = useMemo(() => {
    const expiring = (alerts?.expiring_soon || []).map((item) => ({
      ...item,
      _type: 'expiry' as const,
      _key: `expiry-${item.batch_id ?? item.id}`,
    }));
    const lowStock = (alerts?.low_stock || []).map((item) => ({
      ...item,
      _type: 'stock' as const,
      _key: `stock-${item.id}`,
    }));
    if (alertFilter === 'expiry') return expiring;
    if (alertFilter === 'stock') return lowStock;
    return [...expiring, ...lowStock];
  }, [alerts, alertFilter]);

  if (authLoading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10">
        <Skeleton className="h-64 w-full rounded-3xl" />
      </div>
    );
  }

  if (!isAuthenticated || !isStaff) {
    return (
      <div className="mx-auto max-w-md px-4 py-16 text-center">
        <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-amber-soft text-amber-700">
          <ShieldAlert className="h-8 w-8" />
        </div>
        <h1 className="font-display text-2xl font-extrabold text-brand-ink">
          {t.admin.guardTitle}
        </h1>
        <p className="mt-2 text-sm text-brand-body">
          {isAuthenticated ? t.admin.guardForbidden : t.admin.guardDesc}
        </p>
        {!isAuthenticated && (
          <Button size="lg" className="mt-6" onClick={openAuthModal}>
            {t.nav.login}
          </Button>
        )}
      </div>
    );
  }

  const colTitle = (status: Exclude<OrderStatus, 'cancelled'>) => {
    if (status === 'received') return t.admin.colPending;
    if (status === 'preparing') return t.admin.colPreparing;
    if (status === 'ready') return t.admin.colReady;
    return t.admin.colCompleted;
  };

  const actionLabel = (status: Exclude<OrderStatus, 'cancelled'>) => {
    if (status === 'received') return t.admin.actionStart;
    if (status === 'preparing') return t.admin.actionReady;
    return t.admin.actionComplete;
  };

  const cancelPresets = [
    t.admin.cancelPresetOutOfStock,
    t.admin.cancelPresetCustomer,
    t.admin.cancelPresetNoShow,
    t.admin.cancelPresetDamaged,
  ];

  const discountPreview = discountItem ? getQuickDiscountPreview(discountItem.price, 25) : null;

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      {/* Header & Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-brand-ink sm:text-3xl">
            {t.admin.title}
          </h1>
          <p className="mt-1 text-sm text-brand-body">{t.admin.subtitle}</p>
        </div>

        <div className="flex flex-wrap rounded-xl border border-brand-border bg-white p-1 shadow-sm">
          <button
            type="button"
            onClick={() => setTab('kanban')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'kanban'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <Kanban className="h-4 w-4" />
            <span>{t.admin.tabKanban}</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('banners')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'banners'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <ImageIcon className="h-4 w-4" />
            <span>{t.admin.tabBanners}</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('bundles')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'bundles'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <Gift className="h-4 w-4" />
            <span>{t.admin.tabBundles}</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('requests')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'requests'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <Inbox className="h-4 w-4" />
            <span>{t.admin.tabRequests}</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('procurement')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'procurement'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <Package className="h-4 w-4" />
            <span>{t.admin.tabProcurement}</span>
          </button>
          <button
            type="button"
            onClick={() => setTab('nasiya')}
            className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              tab === 'nasiya'
                ? 'bg-brand-ink text-white'
                : 'text-brand-body hover:text-brand-ink'
            }`}
          >
            <ShieldAlert className="h-4 w-4" />
            <span>{t.admin.tabNasiya}</span>
          </button>
          {isOwner && (
            <button
              type="button"
              onClick={() => setTab('dashboard')}
              className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
                tab === 'dashboard'
                  ? 'bg-brand-ink text-white'
                  : 'text-brand-body hover:text-brand-ink'
              }`}
            >
              <BarChart3 className="h-4 w-4" />
              <span>{t.admin.tabDashboard}</span>
            </button>
          )}
        </div>
      </div>

      {/* Tab: Banners Manager */}
      {tab === 'banners' && <BannersTab />}

      {/* Tab: Bundles (Tayyor to'plamlar) */}
      {tab === 'bundles' && <BundlesTab />}

      {/* Tab: Product Requests (Talablar) */}
      {tab === 'requests' && <RequestsTab />}

      {/* Tab: Procurement (Kirim) */}
      {tab === 'procurement' && <ProcurementTab />}

      {/* Tab: Nasiya Ledger */}
      {tab === 'nasiya' && <NasiyaTab />}

      {/* Tab A: Kanban Operator Workbench */}
      {tab === 'kanban' && (
        <div className="space-y-4">
          {/* Operator toolbar */}
          <div className="flex flex-col gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="info" className="tabular-nums">
                  {t.admin.summaryActive}: {kanbanStats.activeCount}
                </Badge>
                <Badge
                  variant="warning"
                  icon={<Zap className="h-3 w-3" />}
                  className="tabular-nums"
                >
                  {t.admin.summaryExpress}: {kanbanStats.expressCount}
                </Badge>
                <Badge variant="success" className="tabular-nums">
                  {t.admin.summaryReady}: {kanbanStats.readyCount}
                </Badge>
              </div>

              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-pill border border-emerald-200 bg-brand-green-soft px-3 py-1.5 text-xs font-semibold text-emerald-800 tabular-nums">
                  <span className="h-2 w-2 rounded-full bg-brand-green animate-pulse" aria-hidden="true" />
                  {t.admin.liveSync}
                  {ordersUpdatedAt > 0 && ` · ${formatTimeOnly(ordersUpdatedAt)}`}
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  isLoading={ordersFetching && !ordersLoading}
                  onClick={() => void refetchOrders()}
                  leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                >
                  {t.admin.syncNow}
                </Button>
              </div>
            </div>

            <div className="flex flex-col gap-3 md:flex-row md:items-center">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder={t.admin.searchPlaceholder}
                  className="min-h-[44px] w-full rounded-xl border border-brand-border bg-brand-surface pl-10 pr-9 text-sm text-brand-ink focus:border-brand-green focus:bg-white focus:outline-none"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery('')}
                    aria-label={t.common.clear}
                    className="absolute right-2 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-200 hover:text-brand-ink"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>

              {availableSlots.length > 0 && (
                <div className="flex gap-1.5 overflow-x-auto pb-1 md:pb-0 no-scrollbar">
                  <button
                    type="button"
                    onClick={() => setSlotFilter('all')}
                    className={`min-h-[40px] shrink-0 rounded-pill border px-3.5 text-xs font-semibold transition-colors ${
                      slotFilter === 'all'
                        ? 'border-brand-ink bg-brand-ink text-white'
                        : 'border-brand-border bg-white text-brand-body hover:border-slate-300'
                    }`}
                  >
                    {t.admin.slotAll}
                  </button>
                  {availableSlots.map((slot) => (
                    <button
                      key={slot}
                      type="button"
                      onClick={() => setSlotFilter(slot)}
                      className={`min-h-[40px] shrink-0 rounded-pill border px-3.5 text-xs font-semibold transition-colors ${
                        slotFilter === slot
                          ? 'border-brand-green bg-brand-green text-white'
                          : 'border-brand-border bg-white text-brand-body hover:border-brand-green'
                      }`}
                    >
                      {slot}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="flex flex-wrap gap-1.5 border-t border-brand-border pt-3">
              {(
                [
                  ['all', locale === 'ru' ? 'Все' : 'Barchasi'],
                  ['today', locale === 'ru' ? 'Сегодня' : 'Bugungi'],
                  ['tomorrow', locale === 'ru' ? 'Завтра' : 'Ertagagi'],
                  ['ready', locale === 'ru' ? 'Готовы' : 'Tayyor'],
                  ['cash', locale === 'ru' ? 'Наличные' : 'Naqd'],
                  ['nasiya', locale === 'ru' ? 'Насие' : 'Nasiya'],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setQuickFilter(key)}
                  className={`min-h-[36px] rounded-full px-3.5 text-xs font-bold transition-colors ${
                    quickFilter === key
                      ? 'bg-brand-green text-white'
                      : 'border border-brand-border bg-white text-brand-body hover:border-brand-green'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {ordersLoading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-96 rounded-2xl" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              {KANBAN_COLUMNS.map((col) => {
                const colOrders = filteredOrders.filter((o) => o.status === col.status);
                const colHeaderAccent =
                  col.status === 'ready'
                    ? 'border-emerald-200 bg-brand-green-soft/60'
                    : col.status === 'preparing'
                      ? 'border-amber-200 bg-brand-amber-soft/60'
                      : col.status === 'received'
                        ? 'border-sky-200 bg-brand-info-soft/60'
                        : 'border-slate-200 bg-slate-50';

                return (
                  <div
                    key={col.status}
                    className="flex flex-col rounded-2xl border border-brand-border bg-white p-3.5 shadow-card"
                  >
                    <div
                      className={`mb-3 flex items-center justify-between rounded-xl border px-3 py-2.5 ${colHeaderAccent}`}
                    >
                      <h2 className="font-display text-sm font-bold text-brand-ink">
                        {colTitle(col.status)}
                      </h2>
                      <Badge
                        variant={
                          col.status === 'ready'
                            ? 'success'
                            : col.status === 'preparing'
                              ? 'warning'
                              : col.status === 'received'
                                ? 'info'
                                : 'neutral'
                        }
                        className="tabular-nums"
                      >
                        {colOrders.length}
                      </Badge>
                    </div>

                    <div className="flex-1 space-y-3">
                      {colOrders.length === 0 ? (
                        <p className="rounded-xl border border-dashed border-slate-200 py-10 text-center text-xs text-slate-400">
                          {t.admin.emptyColumn}
                        </p>
                      ) : (
                        colOrders.map((order) => {
                          const displayCode = order.code.startsWith('#')
                            ? order.code
                            : `#${order.code}`;
                          const slotLabel = order.pickup_slot
                            ? pick(order.pickup_slot.label_uz, order.pickup_slot.label_ru)
                            : pick(order.pickup_slot_label_uz, order.pickup_slot_label_ru) || '—';
                          const isExpress =
                            Boolean(order.pickup_slot?.is_express) ||
                            slotLabel.toLowerCase().includes('tezkor');
                          const elapsed = formatElapsedMinutes(order.created_at, nowMs);
                          const isCardBusy = transitioningCode === order.code && transitionMutation.isPending;

                          return (
                            <article
                              key={order.code}
                              className={`space-y-2.5 rounded-xl border bg-brand-surface p-3.5 transition-shadow hover:shadow-sm ${
                                isExpress && col.status !== 'completed'
                                  ? 'border-amber-300'
                                  : 'border-brand-border'
                              }`}
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="min-w-0">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <p className="font-mono text-sm font-extrabold text-brand-ink tabular-nums">
                                      {displayCode}
                                    </p>
                                    {isExpress && col.status !== 'completed' && (
                                      <Badge variant="dark" className="px-1.5 py-0.5 text-[10px]">
                                        {t.admin.expressTag}
                                      </Badge>
                                    )}
                                  </div>
                                  <p className="mt-0.5 truncate text-xs font-semibold text-brand-ink">
                                    {order.customer_name}
                                  </p>
                                  <a
                                    href={`tel:${order.customer_phone}`}
                                    className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-brand-green-hover tabular-nums"
                                  >
                                    <Phone className="h-3 w-3" />
                                    {order.customer_phone}
                                  </a>
                                </div>
                                <div className="shrink-0 text-right">
                                  <span className="block text-xs font-extrabold text-brand-ink tabular-nums">
                                    {formatSom(order.total, locale)}
                                  </span>
                                  {col.status !== 'completed' && (
                                    <span
                                      className={`mt-1 inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold tabular-nums ${
                                        elapsed.urgency === 'critical'
                                          ? 'bg-red-100 text-red-800'
                                          : elapsed.urgency === 'warning'
                                            ? 'bg-amber-100 text-amber-800'
                                            : 'bg-emerald-100 text-emerald-800'
                                      }`}
                                    >
                                      <Timer className="h-2.5 w-2.5" />
                                      {elapsed.label}
                                    </span>
                                  )}
                                </div>
                              </div>

                              <div className="space-y-1.5 rounded-lg border border-emerald-200/80 bg-brand-green-soft/50 px-2.5 py-2 text-xs">
                                <div className="flex flex-wrap items-center justify-between gap-1.5">
                                  <span className="inline-flex items-center gap-1 font-bold text-emerald-900 tabular-nums">
                                    <Clock className="h-3.5 w-3.5 text-brand-green" />
                                    {order.pickup_date ? `${order.pickup_date.slice(5)} · ` : ''}
                                    {order.pickup_start_time && order.pickup_end_time
                                      ? `${order.pickup_start_time}–${order.pickup_end_time}`
                                      : slotLabel}
                                  </span>
                                  {(() => {
                                    const pm = getPaymentMethodLabel(order.payment_method, locale);
                                    return (
                                      <Badge variant={pm.tone} className="px-2 py-0.5 text-[10px]">
                                        {pm.short}
                                      </Badge>
                                    );
                                  })()}
                                </div>
                                {col.status !== 'completed' &&
                                  (() => {
                                    const cd = getPickupCountdown(
                                      order.pickup_date,
                                      order.pickup_end_time,
                                      locale,
                                      nowMs,
                                    );
                                    if (!cd) return null;
                                    return (
                                      <span
                                        className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold tabular-nums ${
                                          cd.urgency === 'overdue'
                                            ? 'bg-amber-200 text-amber-950'
                                            : cd.urgency === 'warning'
                                              ? 'bg-amber-100 text-amber-900'
                                              : 'bg-white text-emerald-800'
                                        }`}
                                      >
                                        {cd.label}
                                      </span>
                                    );
                                  })()}
                              </div>

                              <ul className="space-y-1 rounded-lg border border-slate-200/80 bg-white px-2.5 py-2 text-xs text-slate-700">
                                {order.items.slice(0, 4).map((item, idx) => (
                                  <li
                                    key={item.id ?? `${item.product_id}-${idx}`}
                                    className="flex items-center justify-between gap-2"
                                  >
                                    <span className="truncate">
                                      {pick(item.product_name_uz, item.product_name_ru)}
                                    </span>
                                    <span className="shrink-0 font-bold text-brand-ink tabular-nums">
                                      ×{item.quantity}
                                    </span>
                                  </li>
                                ))}
                                {order.items.length > 4 && (
                                  <li className="text-[11px] font-semibold text-slate-400">
                                    +{order.items.length - 4} {t.common.itemsCount}
                                  </li>
                                )}
                              </ul>

                              {order.note && (
                                <p className="rounded-lg border border-amber-200 bg-brand-amber-soft px-2.5 py-1.5 text-[11px] font-medium text-amber-950">
                                  <strong>{t.admin.noteLabel}:</strong> {order.note}
                                </p>
                              )}

                              {col.nextStatus && (
                                <div className="flex gap-2 pt-1">
                                  <Button
                                    variant={col.status === 'ready' ? 'dark' : 'primary'}
                                    size="sm"
                                    fullWidth
                                    isLoading={isCardBusy}
                                    disabled={transitionMutation.isPending && !isCardBusy}
                                    onClick={() => {
                                      if (col.nextStatus === 'completed') {
                                        const defMethod =
                                          order.payment_method === 'card' ||
                                          order.payment_method === 'nasiya'
                                            ? order.payment_method
                                            : 'cash';
                                        setSettlementMethod(defMethod);
                                        setHandoverAccountId(
                                          order.credit_account ? String(order.credit_account) : '',
                                        );
                                        setHandoverPin('');
                                        setHandoverNote('');
                                        setHandoverOrder(order);
                                        return;
                                      }
                                      transitionMutation.mutate({
                                        code: order.code,
                                        targetStatus: col.nextStatus!,
                                      });
                                    }}
                                  >
                                    {actionLabel(col.status)}
                                  </Button>
                                  <button
                                    type="button"
                                    aria-label={t.admin.actionCancel}
                                    disabled={transitionMutation.isPending}
                                    onClick={() => {
                                      setCancelOrder(order);
                                      setCancelReason('');
                                    }}
                                    className="touch-target inline-flex shrink-0 items-center justify-center rounded-xl border border-red-200 bg-white px-2.5 text-brand-danger transition-colors hover:bg-red-50 disabled:opacity-50"
                                  >
                                    <XCircle className="h-4 w-4" />
                                  </button>
                                </div>
                              )}
                            </article>
                          );
                        })
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab B: Owner Analytics Dashboard */}
      {tab === 'dashboard' && isOwner && (
        <div className="space-y-6">
          <FinancePnlPanel />
          {dashLoading ? (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-32 rounded-2xl" />
              ))}
            </div>
          ) : (
            dashboard && (
              <>
                {/* 4 KPI cards with secondary sub-metrics */}
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {[
                    {
                      label: t.admin.kpiRevenue,
                      value: formatSom(dashboard.kpis.today_revenue, locale),
                      sub: `${t.admin.kpiOrdersToday}: ${dashboard.kpis.today_orders_count}`,
                      icon: <TrendingUp className="h-5 w-5 text-brand-green" />,
                      tone: 'bg-brand-green-soft border-emerald-200',
                    },
                    {
                      label: t.admin.kpiReserved,
                      value: formatNumberSpaces(dashboard.kpis.reserved_orders),
                      sub: `${t.admin.kpiCancelled}: ${dashboard.kpis.cancelled_today_count}`,
                      icon: <Package className="h-5 w-5 text-sky-700" />,
                      tone: 'bg-brand-info-soft border-sky-200',
                    },
                    {
                      label: t.admin.kpiLowStock,
                      value: formatNumberSpaces(dashboard.kpis.low_stock_count),
                      sub: `${t.admin.kpiCashback}: ${formatSom(dashboard.kpis.cashback_issued_today, locale)}`,
                      icon: <AlertTriangle className="h-5 w-5 text-amber-700" />,
                      tone: 'bg-brand-amber-soft border-amber-200',
                    },
                    {
                      label: t.admin.kpiExpiring,
                      value: formatNumberSpaces(dashboard.kpis.expiring_soon_count),
                      sub: `≤ 3 ${t.promos.days}`,
                      icon: <Zap className="h-5 w-5 text-red-700" />,
                      tone: 'bg-brand-danger-soft border-red-200',
                    },
                  ].map((kpi) => (
                    <div
                      key={kpi.label}
                      className={`rounded-2xl border p-5 shadow-card ${kpi.tone}`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-bold uppercase tracking-wide text-slate-700">
                          {kpi.label}
                        </p>
                        {kpi.icon}
                      </div>
                      <p className="mt-3 font-display text-2xl font-extrabold text-brand-ink tabular-nums">
                        {kpi.value}
                      </p>
                      <p className="mt-1 text-xs font-medium text-slate-600 tabular-nums">
                        {kpi.sub}
                      </p>
                    </div>
                  ))}
                </div>

                {/* Chart + Top products */}
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                  <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card lg:col-span-8">
                    <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
                      {t.admin.chartTitle}
                    </h2>
                    <div className="h-72 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={dashboard.sales_7d}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                          <XAxis
                            dataKey="label"
                            tick={{ fill: '#475569', fontSize: 12 }}
                            axisLine={false}
                            tickLine={false}
                          />
                          <YAxis
                            tick={{ fill: '#475569', fontSize: 12 }}
                            axisLine={false}
                            tickLine={false}
                            tickFormatter={(v: number) =>
                              v >= 1000 ? `${Math.round(v / 1000)}k` : String(v)
                            }
                          />
                          <Tooltip
                            content={({ active, payload, label }) => {
                              if (!active || !payload?.length) return null;
                              const point = payload[0].payload as {
                                revenue: number;
                                orders_count: number;
                              };
                              return (
                                <div className="rounded-xl border border-slate-700 bg-brand-ink px-3.5 py-2.5 text-xs text-white shadow-floating">
                                  <p className="font-bold text-amber-300">{label}</p>
                                  <p className="mt-1 tabular-nums">
                                    {t.admin.kpiRevenue}:{' '}
                                    <strong>{formatSom(point.revenue, locale)}</strong>
                                  </p>
                                  <p className="tabular-nums text-slate-300">
                                    {t.admin.chartOrdersLabel}:{' '}
                                    <strong>{point.orders_count}</strong>
                                  </p>
                                </div>
                              );
                            }}
                          />
                          <Bar dataKey="revenue" fill="#16A34A" radius={[8, 8, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card lg:col-span-4">
                    <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
                      {t.admin.topProductsTitle}
                    </h2>
                    <div className="space-y-3">
                      {dashboard.top_products.length === 0 ? (
                        <p className="text-sm text-slate-400">{t.common.empty}</p>
                      ) : (
                        dashboard.top_products.slice(0, 6).map((tp, idx) => (
                          <div
                            key={`${tp.id}-${idx}`}
                            className="flex items-center justify-between gap-3 rounded-xl bg-brand-surface p-3"
                          >
                            <div className="min-w-0">
                              <p className="truncate text-sm font-semibold text-brand-ink">
                                {idx + 1}. {pick(tp.name_uz, tp.name_ru)}
                              </p>
                              <p className="text-xs text-slate-500 tabular-nums">
                                {tp.quantity_sold} {t.common.pcs}
                              </p>
                            </div>
                            <span className="shrink-0 text-xs font-extrabold text-brand-green-hover tabular-nums">
                              {formatSom(tp.revenue, locale)}
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              </>
            )
          )}

          {/* Expiry & Low-stock alerts action queue */}
          <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-base font-bold text-brand-ink">
                {t.admin.alertsTitle}
              </h2>
              <div className="flex gap-1.5">
                {[
                  { id: 'all' as const, label: t.admin.alertsAll },
                  { id: 'expiry' as const, label: `${t.admin.alertsExpiring} (${alerts?.expiring_soon?.length ?? 0})` },
                  { id: 'stock' as const, label: `${t.admin.alertsLowStock} (${alerts?.low_stock?.length ?? 0})` },
                ].map((chip) => (
                  <button
                    key={chip.id}
                    type="button"
                    onClick={() => setAlertFilter(chip.id)}
                    className={`min-h-[38px] rounded-pill border px-3.5 text-xs font-semibold transition-colors tabular-nums ${
                      alertFilter === chip.id
                        ? 'border-brand-ink bg-brand-ink text-white'
                        : 'border-brand-border bg-white text-brand-body hover:border-slate-300'
                    }`}
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-brand-border text-xs font-bold uppercase text-slate-500">
                    <th className="py-2.5 pr-4">{t.admin.colProduct}</th>
                    <th className="py-2.5 pr-4">{t.admin.colType}</th>
                    <th className="py-2.5 pr-4">{t.admin.colStock}</th>
                    <th className="py-2.5 pr-4">{t.admin.colExpiry}</th>
                    <th className="py-2.5 pr-4">{t.admin.colPrice}</th>
                    <th className="py-2.5 text-right">{t.admin.colAction}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border">
                  {alertRows.map((item) => (
                    <tr key={item._key} className="hover:bg-brand-surface/70">
                      <td className="py-3 pr-4">
                        <p className="font-semibold text-brand-ink">
                          {pick(item.name_uz, item.name_ru)}
                        </p>
                        {item.unit_label && (
                          <p className="text-[11px] text-slate-500">{item.unit_label}</p>
                        )}
                      </td>
                      <td className="py-3 pr-4">
                        {item._type === 'expiry' ? (
                          <Badge variant={item.days_to_expiry === 0 ? 'danger' : 'warning'}>
                            {item.days_to_expiry === 0
                              ? t.stock.expiresToday
                              : typeof item.days_to_expiry === 'number'
                                ? `${item.days_to_expiry} ${t.stock.expiresInDays}`
                                : t.admin.alertsExpiring}
                          </Badge>
                        ) : (
                          <Badge variant={item.stock <= 0 ? 'danger' : 'warning'}>
                            {item.stock <= 0 ? t.stock.outOfStock : t.admin.alertsLowStock}
                          </Badge>
                        )}
                      </td>
                      <td className="py-3 pr-4 font-semibold tabular-nums">
                        {item.stock} {t.common.pcs}
                      </td>
                      <td className="py-3 pr-4 text-xs text-slate-600 tabular-nums">
                        {item.nearest_expiry_date
                          ? formatDateUz(item.nearest_expiry_date, locale)
                          : '—'}
                      </td>
                      <td className="py-3 pr-4 font-bold tabular-nums">
                        {formatSom(item.price, locale)}
                      </td>
                      <td className="py-3 text-right">
                        <Button
                          variant="amber"
                          size="sm"
                          onClick={() => {
                            setDiscountItem(item);
                            setDiscountReason(t.admin.quickDiscountDefaultReason);
                          }}
                        >
                          {t.admin.quickDiscountBtn}
                        </Button>
                      </td>
                    </tr>
                  ))}
                  {alertRows.length === 0 && (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-sm text-slate-400">
                        {t.common.empty}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Audit Log with structured diffs */}
          <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card">
            <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
              {t.admin.auditLogTitle}
            </h2>
            {auditLogs.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-400">{t.admin.auditEmpty}</p>
            ) : (
              <div className="divide-y divide-brand-border">
                {auditLogs.slice(0, 15).map((log) => {
                  const oldSummary = summarizeAuditDiff(log.old_value);
                  const newSummary = summarizeAuditDiff(log.new_value);
                  return (
                    <div
                      key={log.id}
                      className="flex flex-wrap items-start justify-between gap-3 py-3.5 text-sm"
                    >
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="dark" className="font-mono text-[10px]">
                            {log.action}
                          </Badge>
                          <span className="text-xs font-medium text-slate-500">
                            {log.target_type ? log.target_type : ''}
                            {log.target_id ? ` #${log.target_id}` : ''}
                          </span>
                        </div>
                        {log.reason && (
                          <p className="text-xs font-medium text-brand-ink">{log.reason}</p>
                        )}
                        {(oldSummary || newSummary) && (
                          <div className="flex flex-wrap items-center gap-1.5 text-[11px] font-mono tabular-nums">
                            {oldSummary && (
                              <span className="rounded-md bg-red-50 px-2 py-0.5 text-red-800 border border-red-100">
                                {t.admin.auditBefore}: {oldSummary}
                              </span>
                            )}
                            {oldSummary && newSummary && (
                              <ArrowRight className="h-3 w-3 text-slate-400" />
                            )}
                            {newSummary && (
                              <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-emerald-800 border border-emerald-100">
                                {t.admin.auditAfter}: {newSummary}
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                      <div className="text-right text-xs text-slate-500 tabular-nums">
                        <p className="font-semibold text-slate-700">
                          {log.actor_name || log.actor_phone || t.admin.auditActorSystem}
                        </p>
                        <p>{formatDateTimeUz(log.created_at, locale)}</p>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Cancel Order Modal with quick presets */}
      <Modal
        open={Boolean(cancelOrder)}
        onClose={() => setCancelOrder(null)}
        size="sm"
        title={t.admin.cancelModalTitle}
        description={cancelOrder ? `#${cancelOrder.code.replace(/^#/, '')}` : undefined}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setCancelOrder(null)}>
              {t.common.close}
            </Button>
            <Button
              variant="danger"
              disabled={!cancelReason.trim()}
              isLoading={transitionMutation.isPending}
              onClick={() => {
                if (!cancelOrder) return;
                transitionMutation.mutate({
                  code: cancelOrder.code,
                  targetStatus: 'cancelled',
                  reason: cancelReason.trim(),
                });
              }}
            >
              {t.admin.actionCancel}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {cancelPresets.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setCancelReason(preset)}
                className={`min-h-[36px] rounded-full border px-3 text-xs font-semibold transition-colors ${
                  cancelReason === preset
                    ? 'border-brand-danger bg-brand-danger-soft text-red-900'
                    : 'border-brand-border bg-brand-surface text-brand-body hover:border-slate-300'
                }`}
              >
                {preset}
              </button>
            ))}
          </div>
          <div>
            <label htmlFor="cancel-reason" className="mb-1.5 block text-xs font-semibold text-brand-body">
              {t.admin.cancelReasonLabel}
            </label>
            <textarea
              id="cancel-reason"
              rows={3}
              required
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder={t.admin.cancelReasonPlaceholder}
              className="w-full rounded-xl border border-brand-border p-3 text-sm text-brand-ink focus:border-brand-danger focus:outline-none"
            />
          </div>
        </div>
      </Modal>

      {/* Quick -25% Discount Modal with live impact preview */}
      <Modal
        open={Boolean(discountItem)}
        onClose={() => setDiscountItem(null)}
        size="sm"
        title={t.admin.quickDiscountTitle}
        description={discountItem ? pick(discountItem.name_uz, discountItem.name_ru) : undefined}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDiscountItem(null)}>
              {t.common.close}
            </Button>
            <Button
              variant="amber"
              disabled={!discountReason.trim()}
              isLoading={discountMutation.isPending}
              onClick={() => {
                if (!discountItem) return;
                discountMutation.mutate({
                  id: discountItem.id,
                  reason: discountReason.trim(),
                });
              }}
            >
              {t.common.confirm} (-25%)
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          {discountPreview && (
            <div className="rounded-2xl border border-amber-200 bg-brand-amber-soft p-4 space-y-2.5">
              <p className="text-xs font-bold uppercase tracking-wide text-amber-900">
                {t.admin.quickDiscountImpactTitle}
              </p>
              <div className="grid grid-cols-2 gap-3 tabular-nums">
                <div className="rounded-xl bg-white p-3 border border-amber-200/70">
                  <p className="text-[11px] font-medium text-slate-500">
                    {t.admin.quickDiscountOldPrice}
                  </p>
                  <p className="mt-0.5 text-base font-bold text-slate-400 line-through">
                    {formatSom(discountPreview.oldPrice, locale)}
                  </p>
                </div>
                <div className="rounded-xl bg-white p-3 border border-emerald-200">
                  <p className="text-[11px] font-medium text-emerald-700">
                    {t.admin.quickDiscountNewPrice}
                  </p>
                  <p className="mt-0.5 text-base font-extrabold text-brand-ink">
                    {formatSom(discountPreview.newPrice, locale)}
                  </p>
                </div>
              </div>
              <p className="text-xs font-semibold text-amber-950 tabular-nums">
                {t.admin.quickDiscountSaving}: -{formatSom(discountPreview.saving, locale)}
              </p>
              <p className="text-[11px] text-amber-900/80">{t.admin.quickDiscountFlashNote}</p>
            </div>
          )}

          <div>
            <label htmlFor="discount-reason" className="mb-1.5 block text-xs font-semibold text-brand-body">
              {t.admin.quickDiscountReason}
            </label>
            <textarea
              id="discount-reason"
              rows={3}
              required
              value={discountReason}
              onChange={(e) => setDiscountReason(e.target.value)}
              className="w-full rounded-xl border border-brand-border p-3 text-sm text-brand-ink focus:border-brand-amber focus:outline-none"
            />
          </div>
        </div>
      </Modal>

      {/* Handover Settlement Modal (Naqd / Karta / Nasiya) */}
      <Modal
        open={Boolean(handoverOrder)}
        onClose={() => setHandoverOrder(null)}
        title={
          handoverOrder
            ? `${locale === 'ru' ? 'Выдача заказа' : 'Buyurtmani topshirish'} ${handoverOrder.code}`
            : ''
        }
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setHandoverOrder(null)}>
              {t.common.cancel}
            </Button>
            <Button
              disabled={
                !handoverOrder ||
                (settlementMethod === 'nasiya' && !handoverAccountId)
              }
              isLoading={transitionMutation.isPending}
              onClick={() => {
                if (!handoverOrder) return;
                transitionMutation.mutate({
                  code: handoverOrder.code,
                  targetStatus: 'completed',
                  reason: handoverNote.trim() || undefined,
                  settlement: {
                    settlement_method: settlementMethod,
                    credit_account_id:
                      settlementMethod === 'nasiya' && handoverAccountId
                        ? Number(handoverAccountId)
                        : undefined,
                    owner_pin:
                      settlementMethod === 'nasiya' && handoverPin.trim()
                        ? handoverPin.trim()
                        : undefined,
                  },
                });
              }}
            >
              {locale === 'ru' ? 'Подтвердить выдачу' : 'Topshirishni tasdiqlash'}
            </Button>
          </div>
        }
      >
        {handoverOrder && (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-50 p-3 text-sm tabular-nums">
              <p className="font-bold text-brand-ink">{handoverOrder.customer_name}</p>
              <p className="text-xs text-slate-500">{handoverOrder.customer_phone}</p>
              <p className="mt-1 font-display text-xl font-extrabold text-brand-ink">
                {formatSom(handoverOrder.total, locale)}
              </p>
            </div>

            <div className="grid grid-cols-3 gap-2">
              {(
                [
                  ['cash', locale === 'ru' ? 'Наличные' : 'Naqd oldim'],
                  ['card', locale === 'ru' ? 'Карта' : 'Karta'],
                  ['nasiya', locale === 'ru' ? 'Насие (долг)' : 'Nasiya (qarzga)'],
                ] as const
              ).map(([method, label]) => (
                <button
                  key={method}
                  type="button"
                  onClick={() => setSettlementMethod(method)}
                  className={`min-h-[48px] rounded-xl border px-2 text-xs font-bold transition-all ${
                    settlementMethod === method
                      ? method === 'nasiya'
                        ? 'border-brand-amber bg-brand-amber-soft text-amber-950 ring-1 ring-brand-amber'
                        : 'border-brand-green bg-brand-green-soft text-emerald-900 ring-1 ring-brand-green'
                      : 'border-brand-border bg-white text-brand-body hover:bg-slate-50'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {settlementMethod === 'nasiya' && (
              <div className="space-y-2.5 rounded-xl border border-amber-200 bg-brand-amber-soft/60 p-3">
                <label className="block text-xs font-semibold text-amber-950">
                  {locale === 'ru' ? 'Выберите счёт должника' : 'Qarzdor mijozni tanlang'}
                </label>
                <select
                  value={handoverAccountId}
                  onChange={(e) => setHandoverAccountId(e.target.value)}
                  className="min-h-[44px] w-full rounded-xl border border-amber-300 bg-white px-3 text-sm"
                >
                  <option value="">—</option>
                  {handoverAccounts.map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.customer_name} ({acc.phone}) — Qarz: {formatSom(acc.balance, locale)} / Limit:{' '}
                      {formatSom(acc.credit_limit, locale)}
                    </option>
                  ))}
                </select>
                {selectedHandoverAccount &&
                  selectedHandoverAccount.balance + handoverOrder.total >
                    selectedHandoverAccount.credit_limit && (
                    <div className="space-y-1.5">
                      <p className="text-xs font-bold text-red-700">
                        {locale === 'ru'
                          ? 'Лимит превышен! Нужен PIN владельца.'
                          : 'Limit oshmoqda! Egasi PIN kodi kerak.'}
                      </p>
                      <input
                        type="password"
                        placeholder={t.pos.ownerPinLabel}
                        value={handoverPin}
                        onChange={(e) => setHandoverPin(e.target.value)}
                        className="min-h-[44px] w-full rounded-xl border border-red-300 bg-white px-3 text-sm"
                      />
                    </div>
                  )}
              </div>
            )}

            <input
              type="text"
              placeholder={locale === 'ru' ? 'Комментарий (необязательно)' : 'Izoh (ixtiyoriy)'}
              value={handoverNote}
              onChange={(e) => setHandoverNote(e.target.value)}
              className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
            />
          </div>
        )}
      </Modal>
    </div>
  );
};
