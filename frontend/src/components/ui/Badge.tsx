import React from 'react';

export type BadgeVariant = 'success' | 'warning' | 'danger' | 'dark' | 'neutral' | 'info' | 'discount';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  icon?: React.ReactNode;
}

const variantClasses: Record<BadgeVariant, string> = {
  success: 'bg-brand-green-soft text-emerald-800 border-emerald-200',
  warning: 'bg-brand-amber-soft text-amber-900 border-amber-200',
  danger: 'bg-brand-danger-soft text-red-800 border-red-200',
  dark: 'bg-brand-ink text-white border-slate-800',
  neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  info: 'bg-brand-info-soft text-sky-800 border-sky-200',
  discount: 'bg-brand-amber text-brand-ink border-amber-400',
};

export const Badge: React.FC<BadgeProps> = ({
  variant = 'neutral',
  icon,
  className = '',
  children,
  ...rest
}) => {
  return (
    <span
      className={[
        'inline-flex items-center gap-1 rounded-pill border px-2.5 py-1 text-xs font-semibold leading-none whitespace-nowrap',
        variantClasses[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      {...rest}
    >
      {icon && <span className="shrink-0">{icon}</span>}
      <span>{children}</span>
    </span>
  );
};
