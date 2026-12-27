import React from 'react';
import { Loader2 } from 'lucide-react';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'amber' | 'danger' | 'dark';
export type ButtonSize = 'sm' | 'md' | 'lg';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  fullWidth?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'bg-brand-green text-white hover:bg-brand-green-hover active:scale-[0.99] shadow-sm border border-transparent',
  secondary:
    'bg-brand-green-soft text-brand-green-hover hover:bg-emerald-100 border border-emerald-200',
  outline:
    'bg-white text-brand-ink hover:bg-brand-surface border border-brand-border hover:border-slate-300',
  ghost: 'bg-transparent text-brand-body hover:bg-slate-100 hover:text-brand-ink border border-transparent',
  amber:
    'bg-brand-amber text-brand-ink hover:bg-brand-amber-hover hover:text-white font-semibold shadow-sm border border-transparent',
  danger:
    'bg-brand-danger text-white hover:bg-red-700 shadow-sm border border-transparent',
  dark: 'bg-brand-ink text-white hover:bg-slate-800 shadow-sm border border-transparent',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'min-h-[44px] px-3.5 text-sm rounded-xl gap-1.5',
  md: 'min-h-[44px] px-5 text-sm rounded-control gap-2',
  lg: 'min-h-[48px] px-6 text-base rounded-control gap-2.5',
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      variant = 'primary',
      size = 'md',
      isLoading = false,
      fullWidth = false,
      leftIcon,
      rightIcon,
      className = '',
      disabled,
      children,
      type = 'button',
      ...rest
    },
    ref,
  ) => {
    const isDisabled = disabled || isLoading;
    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        className={[
          'inline-flex items-center justify-center font-semibold transition-all duration-150 select-none',
          'disabled:opacity-50 disabled:cursor-not-allowed disabled:active:scale-100',
          variantClasses[variant],
          sizeClasses[size],
          fullWidth ? 'w-full' : '',
          className,
        ]
          .filter(Boolean)
          .join(' ')}
        {...rest}
      >
        {isLoading ? (
          <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
        ) : (
          leftIcon && <span className="shrink-0">{leftIcon}</span>
        )}
        <span>{children}</span>
        {!isLoading && rightIcon && <span className="shrink-0">{rightIcon}</span>}
      </button>
    );
  },
);

Button.displayName = 'Button';
