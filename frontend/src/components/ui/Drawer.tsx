import React, { useEffect } from 'react';
import { X } from 'lucide-react';

export interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  side?: 'right' | 'left';
  children: React.ReactNode;
  footer?: React.ReactNode;
}

export const Drawer: React.FC<DrawerProps> = ({
  open,
  onClose,
  title,
  subtitle,
  side = 'right',
  children,
  footer,
}) => {
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex" role="dialog" aria-modal="true">
      <div
        className="fixed inset-0 bg-slate-950/55 backdrop-blur-[2px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        className={[
          'relative z-10 flex h-full w-full max-w-md flex-col bg-white shadow-floating border-brand-border',
          side === 'right' ? 'ml-auto border-l' : 'mr-auto border-r',
        ].join(' ')}
      >
        <div className="flex items-start justify-between gap-3 border-b border-brand-border px-5 py-4">
          <div>
            {title && (
              <h2 className="font-display text-lg font-bold text-brand-ink leading-snug">{title}</h2>
            )}
            {subtitle && <p className="mt-0.5 text-sm text-brand-body">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="touch-target -mr-2 -mt-1 inline-flex items-center justify-center rounded-xl text-brand-body hover:bg-slate-100 hover:text-brand-ink transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-4">{children}</div>
        {footer && (
          <div className="border-t border-brand-border bg-white px-5 py-4 shadow-[0_-4px_20px_rgba(15,23,42,0.06)]">
            {footer}
          </div>
        )}
      </aside>
    </div>
  );
};
