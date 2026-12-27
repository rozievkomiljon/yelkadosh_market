import React from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { useToast, type ToastVariant } from '../../lib/toast';

const styles: Record<ToastVariant, string> = {
  success: 'border-emerald-200 bg-white text-brand-ink',
  error: 'border-red-200 bg-white text-brand-ink',
  warning: 'border-amber-200 bg-white text-brand-ink',
  info: 'border-sky-200 bg-white text-brand-ink',
};

const icons: Record<ToastVariant, React.ReactNode> = {
  success: <CheckCircle2 className="h-5 w-5 text-brand-green shrink-0" />,
  error: <XCircle className="h-5 w-5 text-brand-danger shrink-0" />,
  warning: <AlertTriangle className="h-5 w-5 text-brand-amber shrink-0" />,
  info: <Info className="h-5 w-5 text-brand-info shrink-0" />,
};

export const ToastContainer: React.FC = () => {
  const { toasts, dismissToast } = useToast();

  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed bottom-4 left-4 right-4 z-[60] flex flex-col gap-2 sm:left-auto sm:right-5 sm:bottom-5 sm:w-full sm:max-w-sm pointer-events-none"
      aria-live="polite"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          role="status"
          className={[
            'pointer-events-auto flex items-center gap-3 rounded-2xl border px-4 py-3 shadow-floating transition-all',
            styles[toast.variant],
          ].join(' ')}
        >
          {icons[toast.variant]}
          <p className="flex-1 text-sm font-medium leading-snug">{toast.message}</p>
          <button
            type="button"
            onClick={() => dismissToast(toast.id)}
            aria-label="Dismiss"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-100 hover:text-brand-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
    </div>
  );
};
