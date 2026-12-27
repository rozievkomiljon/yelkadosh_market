import React from 'react';
import { Check, Clock, PackageCheck, ShoppingBag, XCircle } from 'lucide-react';
import type { OrderStatus } from '../../types';
import { useI18n } from '../../i18n';

export interface StatusStepperProps {
  status: OrderStatus;
  cancelReason?: string | null;
}

const ORDERED_STEPS: Array<Exclude<OrderStatus, 'cancelled'>> = [
  'received',
  'preparing',
  'ready',
  'completed',
];

export const StatusStepper: React.FC<StatusStepperProps> = ({ status, cancelReason }) => {
  const { t } = useI18n();

  if (status === 'cancelled') {
    return (
      <div
        role="alert"
        className="flex items-start gap-3 rounded-2xl border border-red-200 bg-brand-danger-soft p-4 text-red-900"
      >
        <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-brand-danger" />
        <div>
          <p className="font-display text-base font-bold">{t.orders.cancelledTitle}</p>
          {cancelReason && (
            <p className="mt-1 text-sm text-red-800">
              <span className="font-semibold">{t.orders.cancelledReason}:</span> {cancelReason}
            </p>
          )}
        </div>
      </div>
    );
  }

  const currentIdx = Math.max(0, ORDERED_STEPS.indexOf(status));
  const progressPercent = (currentIdx / (ORDERED_STEPS.length - 1)) * 100;

  const labels: Record<Exclude<OrderStatus, 'cancelled'>, string> = {
    received: t.orders.stepPending,
    preparing: t.orders.stepPreparing,
    ready: t.orders.stepReady,
    completed: t.orders.stepCompleted,
  };

  const hints: Record<Exclude<OrderStatus, 'cancelled'>, string> = {
    received: t.orders.stepHintReceived,
    preparing: t.orders.stepHintPreparing,
    ready: t.orders.stepHintReady,
    completed: t.orders.stepHintCompleted,
  };

  const icons: Record<Exclude<OrderStatus, 'cancelled'>, React.ReactNode> = {
    received: <Clock className="h-4 w-4" />,
    preparing: <ShoppingBag className="h-4 w-4" />,
    ready: <PackageCheck className="h-4 w-4" />,
    completed: <Check className="h-4 w-4" />,
  };

  return (
    <div className="space-y-4">
      <div className="hidden h-2 w-full overflow-hidden rounded-full bg-slate-100 sm:block" aria-hidden="true">
        <div
          className="h-full rounded-full bg-brand-green transition-all duration-500 ease-out"
          style={{ width: `${Math.max(8, progressPercent)}%` }}
        />
      </div>

      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-4 sm:gap-2.5" aria-label={t.orders.title}>
        {ORDERED_STEPS.map((step, idx) => {
          const isDone = idx < currentIdx;
          const isCurrent = idx === currentIdx;
          const isActive = isDone || isCurrent;

          return (
            <li
              key={step}
              aria-current={isCurrent ? 'step' : undefined}
              className={[
                'relative flex items-center gap-3 rounded-2xl border p-3.5 transition-all sm:flex-col sm:items-center sm:p-4 sm:text-center',
                isCurrent
                  ? 'border-brand-green bg-brand-green-soft shadow-sm ring-1 ring-emerald-200'
                  : isDone
                    ? 'border-emerald-200 bg-white'
                    : 'border-brand-border bg-brand-surface',
              ].join(' ')}
            >
              <span
                className={[
                  'flex h-10 w-10 shrink-0 items-center justify-center rounded-full border-2 transition-colors',
                  isDone
                    ? 'border-brand-green bg-brand-green text-white'
                    : isCurrent
                      ? 'border-brand-green bg-white text-brand-green ring-4 ring-emerald-100'
                      : 'border-slate-300 bg-white text-slate-400',
                ].join(' ')}
              >
                {isDone ? <Check className="h-4 w-4 stroke-[2.5]" /> : icons[step]}
              </span>
              <div className="min-w-0">
                <p
                  className={[
                    'text-sm font-bold leading-tight',
                    isActive ? 'text-brand-ink' : 'text-slate-500',
                  ].join(' ')}
                >
                  {labels[step]}
                </p>
                <p className="mt-1 text-xs leading-snug text-slate-500">
                  {hints[step]}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
};
