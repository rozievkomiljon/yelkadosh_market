import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download, TrendingUp, AlertTriangle } from 'lucide-react';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { api } from '../../lib/api';
import { formatSom } from '../../lib/format';
import { Badge, Button, Skeleton } from '../ui';

type RangeKey = 'today' | '7d' | '30d';

export const FinancePnlPanel: React.FC = () => {
  const { locale, pick } = useI18n();
  const { showToast } = useToast();
  const [range, setRange] = useState<RangeKey>('7d');
  const [exporting, setExporting] = useState<'csv' | 'xlsx' | null>(null);

  const { data: pnl, isLoading } = useQuery({
    queryKey: ['admin-finance-pnl', range],
    queryFn: () => api.getFinancePnl(range),
  });

  const handleExport = async (fmt: 'csv' | 'xlsx') => {
    try {
      setExporting(fmt);
      await api.downloadFinanceExport(range, fmt);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Export xatolik', 'error');
    } finally {
      setExporting(null);
    }
  };

  const rangeLabels: Record<RangeKey, string> = {
    today: locale === 'ru' ? 'Сегодня' : 'Bugun',
    '7d': locale === 'ru' ? '7 дней' : '7 kun',
    '30d': locale === 'ru' ? '30 дней' : '30 kun',
  };

  if (isLoading || !pnl) {
    return (
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-28 rounded-2xl" />
        ))}
      </div>
    );
  }

  const s = pnl.summary;

  return (
    <div className="space-y-4">
      {/* Range & Export Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div>
          <h2 className="flex items-center gap-2 font-display text-lg font-extrabold text-brand-ink">
            <TrendingUp className="h-5 w-5 text-brand-green" />
            {locale === 'ru' ? 'Финансы и P&L (Реальная прибыль)' : 'Moliya va P&L (Haqiqiy foyda)'}
          </h2>
          <p className="text-xs text-slate-500 tabular-nums">
            {pnl.start_date} — {pnl.end_date}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-brand-border bg-slate-50 p-1">
            {(['today', '7d', '30d'] as const).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setRange(key)}
                className={`min-h-[36px] rounded-lg px-3 text-xs font-bold transition-colors ${
                  range === key ? 'bg-brand-ink text-white' : 'text-brand-body hover:text-brand-ink'
                }`}
              >
                {rangeLabels[key]}
              </button>
            ))}
          </div>
          <Button
            variant="outline"
            size="sm"
            isLoading={exporting === 'csv'}
            leftIcon={<Download className="h-3.5 w-3.5" />}
            onClick={() => void handleExport('csv')}
          >
            CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            isLoading={exporting === 'xlsx'}
            leftIcon={<Download className="h-3.5 w-3.5" />}
            onClick={() => void handleExport('xlsx')}
          >
            Excel
          </Button>
        </div>
      </div>

      {/* P&L KPI Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 tabular-nums">
        <div className="rounded-2xl border border-emerald-200 bg-brand-green-soft p-4 shadow-card">
          <p className="text-xs font-semibold text-emerald-800">
            {locale === 'ru' ? 'Выручка (POS + C&C)' : 'Tushum (POS + C&C)'}
          </p>
          <p className="mt-1 font-display text-xl font-extrabold text-brand-ink">
            {formatSom(s.total_revenue, locale)}
          </p>
          <p className="mt-1 text-[11px] text-emerald-900">
            POS: {formatSom(s.pos_revenue, locale)} · C&C: {formatSom(s.click_collect_revenue, locale)}
          </p>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-white p-4 shadow-card">
          <p className="text-xs font-semibold text-slate-500">
            {locale === 'ru' ? 'Валовая прибыль' : 'Yalpi foyda'}
          </p>
          <p className="mt-1 font-display text-xl font-extrabold text-emerald-700">
            {formatSom(s.gross_profit, locale)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">
            {locale === 'ru' ? 'Маржа' : 'Marja'}: <strong>{s.margin_percent}%</strong> · COGS:{' '}
            {formatSom(s.cogs, locale)}
          </p>
        </div>

        <div className="rounded-2xl border border-amber-200 bg-brand-amber-soft p-4 shadow-card">
          <p className="text-xs font-semibold text-amber-800">
            {locale === 'ru' ? 'Возвраты и отмены' : 'Qaytarish va bekor'}
          </p>
          <p className="mt-1 font-display text-xl font-extrabold text-amber-950">
            {formatSom(s.refunds_total, locale)}
          </p>
          <p className="mt-1 text-[11px] text-amber-900">{s.refunds_count} ta</p>
        </div>

        <div className="rounded-2xl border border-sky-200 bg-white p-4 shadow-card">
          <p className="text-xs font-semibold text-sky-800">
            {locale === 'ru' ? 'Активный долг насие' : 'Aktiv nasiya qarzi'}
          </p>
          <p className="mt-1 font-display text-xl font-extrabold text-brand-ink">
            {formatSom(s.total_active_debt, locale)}
          </p>
          <p className="mt-1 text-[11px] text-red-700">
            {locale === 'ru' ? 'Просрочено' : 'Muddati o‘tgan'}: {formatSom(s.overdue_debt, locale)}
          </p>
        </div>

        <div
          className={`rounded-2xl border p-4 shadow-card ${
            s.shift_discrepancy_net === 0
              ? 'border-brand-border bg-white'
              : 'border-red-200 bg-red-50/70'
          }`}
        >
          <p className="text-xs font-semibold text-slate-600">
            {locale === 'ru' ? 'Расхождения кассы' : 'Kassa farqlari'}
          </p>
          <p
            className={`mt-1 font-display text-xl font-extrabold ${
              s.shift_discrepancy_net === 0 ? 'text-emerald-700' : 'text-red-700'
            }`}
          >
            {formatSom(s.shift_discrepancy_net, locale)}
          </p>
          <p className="mt-1 text-[11px] text-slate-500">{s.shift_discrepancy_count} smena</p>
        </div>
      </div>

      {/* Revenue Split & Gross Profit Chart */}
      {pnl.daily.length > 0 && (
        <div className="rounded-2xl border border-brand-border bg-white p-4 shadow-card">
          <h3 className="mb-3 font-display text-sm font-bold text-brand-ink">
            {locale === 'ru' ? 'Динамика выручки и прибыли' : 'Tushum va yalpi foyda dinamikasi'}
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={pnl.daily}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="pos_revenue" name="POS" stackId="rev" fill="#16A34A" radius={[0, 0, 0, 0]} />
                <Bar dataKey="online_revenue" name="Click & Collect" stackId="rev" fill="#0F172A" radius={[4, 4, 0, 0]} />
                <Bar dataKey="gross_profit" name={locale === 'ru' ? 'Прибыль' : 'Foyda'} fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Dead Stock Table */}
      <div className="rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-display text-sm font-bold text-brand-ink">
            <AlertTriangle className="h-4 w-4 text-brand-amber" />
            {locale === 'ru'
              ? 'Неликвид (0 продаж за 14+ дней)'
              : 'O‘lik zaxira (14+ kunda 0 sotuv)'}
          </h3>
          <Badge variant="warning" className="tabular-nums">
            {pnl.dead_stock.length} ta · {formatSom(s.dead_stock_frozen_value, locale)}
          </Badge>
        </div>

        {pnl.dead_stock.length === 0 ? (
          <p className="py-4 text-center text-xs text-slate-500">—</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-xs tabular-nums">
              <thead className="border-b border-brand-border bg-slate-50 font-semibold text-slate-500">
                <tr>
                  <th className="px-3 py-2">{locale === 'ru' ? 'Товар' : 'Mahsulot'}</th>
                  <th className="px-3 py-2 text-right">{locale === 'ru' ? 'Остаток' : 'Qoldiq'}</th>
                  <th className="px-3 py-2 text-right">{locale === 'ru' ? 'Себестоимость' : 'Tannarx'}</th>
                  <th className="px-3 py-2 text-right">{locale === 'ru' ? 'Заморожено' : 'Muzlatilgan'}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-brand-border">
                {pnl.dead_stock.slice(0, 12).map((item) => (
                  <tr key={item.product_id}>
                    <td className="px-3 py-2 font-semibold text-brand-ink">
                      {pick(item.name_uz, item.name_ru)}
                    </td>
                    <td className="px-3 py-2 text-right">
                      {item.available_stock} {item.unit}
                    </td>
                    <td className="px-3 py-2 text-right">{formatSom(item.cost_price, locale)}</td>
                    <td className="px-3 py-2 text-right font-bold text-amber-900">
                      {formatSom(item.frozen_value, locale)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
