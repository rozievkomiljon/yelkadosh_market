import React, { useState } from 'react';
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
  BarChart3,
  Clock,
  Kanban,
  Package,
  ShieldAlert,
  TrendingUp,
  XCircle,
  Zap,
} from 'lucide-react';
import type { AlertItem, Order, OrderStatus } from '../types';
import { useAuth } from '../lib/auth';
import { useI18n } from '../i18n';
import { useToast } from '../lib/toast';
import { api, ApiError } from '../lib/api';
import { formatDateTimeUz, formatDateUz, formatNumberSpaces, formatSom } from '../lib/format';
import { Badge, Button, Modal, Skeleton } from '../components/ui';

type AdminTab = 'kanban' | 'dashboard';

const KANBAN_COLUMNS: Array<{
  status: Exclude<OrderStatus, 'cancelled'>;
  nextStatus?: OrderStatus;
}> = [
  { status: 'pending', nextStatus: 'preparing' },
  { status: 'preparing', nextStatus: 'ready' },
  { status: 'ready', nextStatus: 'completed' },
  { status: 'completed' },
];

export const AdminPage: React.FC = () => {
  const { isAuthenticated, isStaff, isOwner, isLoading: authLoading, openAuthModal } = useAuth();
  const { locale, t, pick } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<AdminTab>('kanban');
  const [cancelOrder, setCancelOrder] = useState<Order | null>(null);
  const [cancelReason, setCancelReason] = useState('');
  const [discountItem, setDiscountItem] = useState<AlertItem | null>(null);
  const [discountReason, setDiscountReason] = useState(t.admin.quickDiscountDefaultReason);

  const { data: orders = [], isLoading: ordersLoading } = useQuery({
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
    queryFn: () => api.getAuditLogs(),
    enabled: isOwner && tab === 'dashboard',
  });

  const transitionMutation = useMutation({
    mutationFn: ({
      code,
      targetStatus,
      reason,
    }: {
      code: string;
      targetStatus: OrderStatus;
      reason?: string;
    }) => api.transitionOrder(code, targetStatus, reason),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-orders'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-dashboard'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
      setCancelOrder(null);
      setCancelReason('');
      showToast(t.admin.statusUpdated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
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
    if (status === 'pending') return t.admin.colPending;
    if (status === 'preparing') return t.admin.colPreparing;
    if (status === 'ready') return t.admin.colReady;
    return t.admin.colCompleted;
  };

  const actionLabel = (status: Exclude<OrderStatus, 'cancelled'>) => {
    if (status === 'pending') return t.admin.actionStart;
    if (status === 'preparing') return t.admin.actionReady;
    return t.admin.actionComplete;
  };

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

        <div className="inline-flex rounded-xl border border-brand-border bg-white p-1 shadow-sm">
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

      {/* Tab A: Kanban Queue */}
      {tab === 'kanban' && (
        <>
          {ordersLoading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-96 rounded-2xl" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
              {KANBAN_COLUMNS.map((col) => {
                const colOrders = orders.filter((o) => o.status === col.status);
                return (
                  <div
                    key={col.status}
                    className="flex flex-col rounded-2xl border border-brand-border bg-white p-3.5 shadow-card"
                  >
                    <div className="mb-3 flex items-center justify-between border-b border-brand-border pb-2.5">
                      <h2 className="font-display text-sm font-bold text-brand-ink">
                        {colTitle(col.status)}
                      </h2>
                      <Badge
                        variant={
                          col.status === 'ready'
                            ? 'success'
                            : col.status === 'preparing'
                              ? 'warning'
                              : col.status === 'pending'
                                ? 'info'
                                : 'neutral'
                        }
                      >
                        {colOrders.length}
                      </Badge>
                    </div>

                    <div className="flex-1 space-y-3">
                      {colOrders.length === 0 ? (
                        <p className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-xs text-slate-400">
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

                          return (
                            <article
                              key={order.code}
                              className="rounded-xl border border-brand-border bg-brand-surface p-3.5 space-y-2.5"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <p className="font-mono text-sm font-extrabold text-brand-ink tabular-nums">
                                    {displayCode}
                                  </p>
                                  <p className="text-xs font-semibold text-brand-body">
                                    {order.customer_name}
                                  </p>
                                </div>
                                <span className="text-xs font-extrabold text-brand-ink tabular-nums">
                                  {formatSom(order.total, locale)}
                                </span>
                              </div>

                              <div className="flex items-center gap-1.5 text-xs font-medium text-emerald-800">
                                <Clock className="h-3.5 w-3.5" />
                                <span>{slotLabel}</span>
                              </div>

                              <p className="text-xs text-slate-500 line-clamp-2">
                                {order.items
                                  .map((i) => `${pick(i.product_name_uz, i.product_name_ru)} ×${i.quantity}`)
                                  .join(', ')}
                              </p>

                              {col.nextStatus && (
                                <div className="flex gap-2 pt-1">
                                  <Button
                                    variant={col.status === 'ready' ? 'dark' : 'primary'}
                                    size="sm"
                                    fullWidth
                                    isLoading={transitionMutation.isPending}
                                    onClick={() =>
                                      transitionMutation.mutate({
                                        code: order.code,
                                        targetStatus: col.nextStatus!,
                                      })
                                    }
                                  >
                                    {actionLabel(col.status)}
                                  </Button>
                                  <button
                                    type="button"
                                    aria-label={t.admin.actionCancel}
                                    onClick={() => {
                                      setCancelOrder(order);
                                      setCancelReason('');
                                    }}
                                    className="touch-target inline-flex shrink-0 items-center justify-center rounded-xl border border-red-200 bg-white px-2.5 text-brand-danger hover:bg-red-50"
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
        </>
      )}

      {/* Tab B: Owner Dashboard */}
      {tab === 'dashboard' && isOwner && (
        <div className="space-y-6">
          {dashLoading ? (
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-28 rounded-2xl" />
              ))}
            </div>
          ) : (
            dashboard && (
              <>
                {/* 4 KPI cards */}
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {[
                    {
                      label: t.admin.kpiRevenue,
                      value: formatSom(dashboard.kpis.today_revenue, locale),
                      icon: <TrendingUp className="h-5 w-5 text-brand-green" />,
                      tone: 'bg-brand-green-soft border-emerald-200',
                    },
                    {
                      label: t.admin.kpiReserved,
                      value: formatNumberSpaces(dashboard.kpis.reserved_orders),
                      icon: <Package className="h-5 w-5 text-sky-700" />,
                      tone: 'bg-brand-info-soft border-sky-200',
                    },
                    {
                      label: t.admin.kpiLowStock,
                      value: formatNumberSpaces(dashboard.kpis.low_stock_count),
                      icon: <AlertTriangle className="h-5 w-5 text-amber-700" />,
                      tone: 'bg-brand-amber-soft border-amber-200',
                    },
                    {
                      label: t.admin.kpiExpiring,
                      value: formatNumberSpaces(dashboard.kpis.expiring_soon_count),
                      icon: <Zap className="h-5 w-5 text-red-700" />,
                      tone: 'bg-brand-danger-soft border-red-200',
                    },
                  ].map((kpi) => (
                    <div
                      key={kpi.label}
                      className={`rounded-2xl border p-5 shadow-card ${kpi.tone}`}
                    >
                      <div className="flex items-center justify-between">
                        <p className="text-xs font-bold uppercase tracking-wide text-slate-700">
                          {kpi.label}
                        </p>
                        {kpi.icon}
                      </div>
                      <p className="mt-3 font-display text-2xl font-extrabold text-brand-ink tabular-nums">
                        {kpi.value}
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
                            formatter={(val: number) => [formatSom(val, locale), t.admin.kpiRevenue]}
                            contentStyle={{
                              borderRadius: '12px',
                              border: '1px solid #E2E8F0',
                              boxShadow: '0 10px 26px rgba(15,23,42,0.09)',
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
                            key={tp.id}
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

          {/* Expiry & Low-stock alerts with one-click -25% */}
          <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card">
            <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
              {t.admin.alertsTitle}
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[600px] text-left text-sm">
                <thead>
                  <tr className="border-b border-brand-border text-xs font-bold uppercase text-slate-500">
                    <th className="py-2.5 pr-4">{locale === 'ru' ? 'Товар' : 'Mahsulot'}</th>
                    <th className="py-2.5 pr-4">{locale === 'ru' ? 'Тип' : 'Tur'}</th>
                    <th className="py-2.5 pr-4">{locale === 'ru' ? 'Остаток' : 'Qoldiq'}</th>
                    <th className="py-2.5 pr-4">{locale === 'ru' ? 'Срок' : 'Muddat'}</th>
                    <th className="py-2.5 pr-4">{locale === 'ru' ? 'Цена' : 'Narx'}</th>
                    <th className="py-2.5 text-right">{locale === 'ru' ? 'Действие' : 'Harakat'}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border">
                  {[
                    ...(alerts?.expiring_soon || []).map((item) => ({ ...item, _type: 'expiry' as const })),
                    ...(alerts?.low_stock || []).map((item) => ({ ...item, _type: 'stock' as const })),
                  ].map((item) => (
                    <tr key={`${item._type}-${item.id}`}>
                      <td className="py-3 pr-4 font-semibold text-brand-ink">
                        {pick(item.name_uz, item.name_ru)}
                      </td>
                      <td className="py-3 pr-4">
                        {item._type === 'expiry' ? (
                          <Badge variant="danger">{t.admin.alertsExpiring}</Badge>
                        ) : (
                          <Badge variant="warning">{t.admin.alertsLowStock}</Badge>
                        )}
                      </td>
                      <td className="py-3 pr-4 font-semibold tabular-nums">
                        {item.stock} {t.common.pcs}
                      </td>
                      <td className="py-3 pr-4 text-xs text-slate-600 tabular-nums">
                        {item.nearest_expiry_date ? formatDateUz(item.nearest_expiry_date, locale) : '—'}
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
                  {!alerts?.expiring_soon?.length && !alerts?.low_stock?.length && (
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

          {/* Audit Log */}
          <div className="rounded-2xl border border-brand-border bg-white p-5 shadow-card">
            <h2 className="mb-4 font-display text-base font-bold text-brand-ink">
              {t.admin.auditLogTitle}
            </h2>
            {auditLogs.length === 0 ? (
              <p className="py-6 text-center text-sm text-slate-400">{t.admin.auditEmpty}</p>
            ) : (
              <div className="divide-y divide-brand-border">
                {auditLogs.slice(0, 12).map((log) => (
                  <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                    <div>
                      <p className="font-semibold text-brand-ink">
                        {log.action}{' '}
                        <span className="font-normal text-slate-500">
                          {log.target_type ? `· ${log.target_type}` : ''}{' '}
                          {log.target_id ? `#${log.target_id}` : ''}
                        </span>
                      </p>
                      {log.reason && <p className="text-xs text-brand-body">{log.reason}</p>}
                    </div>
                    <div className="text-right text-xs text-slate-500 tabular-nums">
                      <p className="font-semibold text-slate-700">
                        {log.actor_name || log.actor_phone || 'System'}
                      </p>
                      <p>{formatDateTimeUz(log.created_at, locale)}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Cancel Order Modal */}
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
      </Modal>

      {/* Quick -25% Discount Modal */}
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
      </Modal>
    </div>
  );
};
