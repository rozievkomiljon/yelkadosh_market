import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BookOpen, History, Plus, Search, Wallet } from 'lucide-react';
import type { CreditAccount } from '../../types';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { api, ApiError } from '../../lib/api';
import { formatDateTimeUz, formatDateUz, formatSom, generateIdempotencyKey } from '../../lib/format';
import { Badge, Button, Drawer, Modal } from '../ui';

type NasiyaFilter = 'all' | 'active_debt' | 'overdue' | 'due_soon';

export const NasiyaTab: React.FC = () => {
  const { locale, t } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<NasiyaFilter>('all');
  const [createOpen, setCreateOpen] = useState(false);
  const [repayAccount, setRepayAccount] = useState<CreditAccount | null>(null);
  const [historyAccount, setHistoryAccount] = useState<CreditAccount | null>(null);

  // Create form
  const [custName, setCustName] = useState('');
  const [custPhone, setCustPhone] = useState('');
  const [custLimit, setCustLimit] = useState('500000');
  const [custDueDays, setCustDueDays] = useState('14');
  const [custTgId, setCustTgId] = useState('');

  // Repay form
  const [repayAmount, setRepayAmount] = useState('');
  const [repayMethod, setRepayMethod] = useState<'cash' | 'card' | 'transfer'>('cash');
  const [repayNote, setRepayNote] = useState('');

  const { data: accounts = [], isLoading } = useQuery({
    queryKey: ['nasiya-accounts', search, filter],
    queryFn: () => api.getNasiyaAccounts({ search, filter }),
  });

  const { data: allAccounts = [] } = useQuery({
    queryKey: ['nasiya-accounts-summary'],
    queryFn: () => api.getNasiyaAccounts(),
  });

  const { data: transactions = [], isLoading: txLoading } = useQuery({
    queryKey: ['nasiya-transactions', historyAccount?.id],
    queryFn: () => api.getNasiyaTransactions(historyAccount!.id),
    enabled: Boolean(historyAccount),
  });

  const stats = useMemo(() => {
    const totalDebt = allAccounts.reduce((sum, a) => sum + a.balance, 0);
    const overdueCount = allAccounts.filter((a) => a.status_flag === 'overdue').length;
    const dueSoonCount = allAccounts.filter((a) => a.status_flag === 'due_soon').length;
    return { totalDebt, overdueCount, dueSoonCount };
  }, [allAccounts]);

  const createMutation = useMutation({
    mutationFn: () =>
      api.createNasiyaAccount({
        customer_name: custName.trim(),
        phone: custPhone.trim(),
        credit_limit: Number(custLimit || 500000),
        due_days: Number(custDueDays || 14),
        telegram_chat_id: custTgId.trim() ? Number(custTgId.trim()) : null,
      }),
    onSuccess: () => {
      showToast(t.nasiya.accountCreated, 'success');
      setCreateOpen(false);
      setCustName('');
      setCustPhone('');
      setCustTgId('');
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts-summary'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const repayMutation = useMutation({
    mutationFn: () =>
      api.repayNasiya(
        repayAccount!.id,
        {
          amount: Number(repayAmount || 0),
          payment_method: repayMethod,
          note: repayNote.trim(),
        },
        generateIdempotencyKey(),
      ),
    onSuccess: () => {
      showToast(t.nasiya.repaidSuccess, 'success');
      setRepayAccount(null);
      setRepayAmount('');
      setRepayNote('');
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts'] });
      void queryClient.invalidateQueries({ queryKey: ['nasiya-accounts-summary'] });
      void queryClient.invalidateQueries({ queryKey: ['pos-current-shift'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const statusBadge = (flag: CreditAccount['status_flag']) => {
    if (flag === 'overdue') return <Badge variant="danger">{t.nasiya.statusOverdue}</Badge>;
    if (flag === 'due_soon') return <Badge variant="warning">{t.nasiya.statusDueSoon}</Badge>;
    if (flag === 'ok') return <Badge variant="info">{t.nasiya.statusOk}</Badge>;
    return <Badge variant="success">{t.nasiya.statusClear}</Badge>;
  };

  return (
    <div className="space-y-4">
      {/* KPI Strip */}
      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-2xl border border-brand-border bg-white p-4 shadow-card">
          <p className="text-xs font-semibold text-brand-body">{t.nasiya.totalDebt}</p>
          <p className="mt-1 font-display text-2xl font-extrabold tabular-nums text-brand-ink">
            {formatSom(stats.totalDebt, locale)}
          </p>
        </div>
        <div className="rounded-2xl border border-red-200 bg-red-50/70 p-4 shadow-card">
          <p className="text-xs font-semibold text-red-700">{t.nasiya.overdueCount}</p>
          <p className="mt-1 font-display text-2xl font-extrabold tabular-nums text-red-800">
            {stats.overdueCount}
          </p>
        </div>
        <div className="rounded-2xl border border-amber-200 bg-brand-amber-soft p-4 shadow-card">
          <p className="text-xs font-semibold text-amber-800">{t.nasiya.dueSoonCount}</p>
          <p className="mt-1 font-display text-2xl font-extrabold tabular-nums text-amber-900">
            {stats.dueSoonCount}
          </p>
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card md:flex-row md:items-center md:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t.nasiya.searchPlaceholder}
              className="min-h-[44px] w-full rounded-xl border border-brand-border bg-brand-surface pl-9 pr-3 text-sm"
            />
          </div>
          {(
            [
              ['all', t.nasiya.filterAll],
              ['active_debt', t.nasiya.filterActive],
              ['overdue', t.nasiya.filterOverdue],
              ['due_soon', t.nasiya.filterDueSoon],
            ] as const
          ).map(([val, label]) => (
            <button
              key={val}
              type="button"
              onClick={() => setFilter(val)}
              className={`min-h-[40px] rounded-xl px-3 text-xs font-bold transition-colors ${
                filter === val
                  ? 'bg-brand-ink text-white'
                  : 'border border-brand-border text-brand-body hover:bg-slate-50'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <Button leftIcon={<Plus className="h-4 w-4" />} onClick={() => setCreateOpen(true)}>
          {t.nasiya.newAccount}
        </Button>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-2xl border border-brand-border bg-white shadow-card">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="border-b border-brand-border bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">{t.nasiya.customer}</th>
              <th className="px-4 py-3 text-right">{t.nasiya.balance}</th>
              <th className="px-4 py-3 text-right">{t.nasiya.limit}</th>
              <th className="px-4 py-3">{t.nasiya.dueDate}</th>
              <th className="px-4 py-3">{t.nasiya.status}</th>
              <th className="px-4 py-3 text-right">Amal</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-brand-border">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                  ...
                </td>
              </tr>
            ) : accounts.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">
                  {t.nasiya.emptyAccounts}
                </td>
              </tr>
            ) : (
              accounts.map((acc) => (
                <tr key={acc.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-brand-ink">{acc.customer_name}</p>
                    <p className="text-xs text-slate-400 tabular-nums">{acc.phone}</p>
                  </td>
                  <td className="px-4 py-3 text-right font-extrabold tabular-nums text-brand-ink">
                    {formatSom(acc.balance, locale)}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums text-slate-500">
                    {formatSom(acc.credit_limit, locale)}
                  </td>
                  <td className="px-4 py-3 text-xs tabular-nums text-slate-600">
                    {acc.next_due_date ? formatDateUz(acc.next_due_date, locale) : '—'}
                  </td>
                  <td className="px-4 py-3">{statusBadge(acc.status_flag)}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-2">
                      {acc.balance > 0 && (
                        <Button
                          size="sm"
                          leftIcon={<Wallet className="h-3.5 w-3.5" />}
                          onClick={() => {
                            setRepayAccount(acc);
                            setRepayAmount(String(acc.balance));
                          }}
                        >
                          {t.nasiya.repayBtn}
                        </Button>
                      )}
                      <Button
                        variant="outline"
                        size="sm"
                        leftIcon={<History className="h-3.5 w-3.5" />}
                        onClick={() => setHistoryAccount(acc)}
                      >
                        {t.nasiya.historyBtn}
                      </Button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Create Credit Account Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t.nasiya.newAccount}
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setCreateOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button
              disabled={!custName.trim() || !custPhone.trim()}
              isLoading={createMutation.isPending}
              onClick={() => createMutation.mutate()}
            >
              {t.common.save}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <input
            type="text"
            placeholder="Mijoz F.I.Sh"
            value={custName}
            onChange={(e) => setCustName(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <input
            type="tel"
            placeholder="+998 90 000 00 00"
            value={custPhone}
            onChange={(e) => setCustPhone(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold">{t.nasiya.limit}</label>
              <input
                type="number"
                value={custLimit}
                onChange={(e) => setCustLimit(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t.nasiya.dueDaysLabel}</label>
              <input
                type="number"
                value={custDueDays}
                onChange={(e) => setCustDueDays(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm tabular-nums"
              />
            </div>
          </div>
          <input
            type="number"
            placeholder="Telegram Chat ID (ixtiyoriy)"
            value={custTgId}
            onChange={(e) => setCustTgId(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
        </div>
      </Modal>

      {/* Repayment Modal */}
      <Modal
        open={Boolean(repayAccount)}
        onClose={() => setRepayAccount(null)}
        title={t.nasiya.repayTitle}
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setRepayAccount(null)}>
              {t.common.cancel}
            </Button>
            <Button
              disabled={
                !repayAccount ||
                Number(repayAmount || 0) <= 0 ||
                Number(repayAmount || 0) > (repayAccount?.balance ?? 0)
              }
              isLoading={repayMutation.isPending}
              onClick={() => repayMutation.mutate()}
            >
              {t.common.save}
            </Button>
          </div>
        }
      >
        {repayAccount && (
          <div className="space-y-3">
            <div className="rounded-xl bg-slate-50 p-3 text-sm tabular-nums">
              <p className="font-bold text-brand-ink">{repayAccount.customer_name}</p>
              <p className="text-xs text-slate-500">
                {t.nasiya.balance}: {formatSom(repayAccount.balance, locale)}
              </p>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t.nasiya.amountLabel}</label>
              <input
                type="number"
                min={1}
                max={repayAccount.balance}
                value={repayAmount}
                onChange={(e) => setRepayAmount(e.target.value)}
                className="min-h-[48px] w-full rounded-xl border border-brand-border px-3 text-base font-bold tabular-nums"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">{t.nasiya.methodLabel}</label>
              <select
                value={repayMethod}
                onChange={(e) => setRepayMethod(e.target.value as 'cash' | 'card' | 'transfer')}
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white px-3 text-sm"
              >
                <option value="cash">{t.pos.cash}</option>
                <option value="card">{t.pos.card}</option>
                <option value="transfer">Transfer</option>
              </select>
            </div>
            <input
              type="text"
              placeholder={t.nasiya.noteLabel}
              value={repayNote}
              onChange={(e) => setRepayNote(e.target.value)}
              className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
            />
          </div>
        )}
      </Modal>

      {/* Ledger History Drawer */}
      <Drawer
        open={Boolean(historyAccount)}
        onClose={() => setHistoryAccount(null)}
        title={
          historyAccount ? `${t.nasiya.historyTitle} — ${historyAccount.customer_name}` : ''
        }
      >
        <div className="space-y-3 p-4">
          {txLoading ? (
            <p className="text-sm text-slate-400">...</p>
          ) : transactions.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-500">
              <BookOpen className="mx-auto mb-2 h-8 w-8 text-slate-300" />
              —
            </div>
          ) : (
            transactions.map((tx) => (
              <div
                key={tx.id}
                className="rounded-xl border border-brand-border bg-white p-3 text-xs tabular-nums"
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge
                    variant={
                      tx.tx_type === 'repayment'
                        ? 'success'
                        : tx.tx_type === 'debt_add'
                          ? 'warning'
                          : 'info'
                    }
                  >
                    {tx.tx_type}
                  </Badge>
                  <span
                    className={`text-sm font-extrabold ${
                      tx.amount < 0 ? 'text-emerald-700' : 'text-red-700'
                    }`}
                  >
                    {tx.amount > 0 ? '+' : ''}
                    {formatSom(tx.amount, locale)}
                  </span>
                </div>
                <p className="mt-1.5 text-slate-600">{tx.note || '—'}</p>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                  <span>{formatDateTimeUz(tx.created_at, locale)}</span>
                  <span>
                    Qoldiq: <strong className="text-brand-ink">{formatSom(tx.balance_after, locale)}</strong>
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </Drawer>
    </div>
  );
};
