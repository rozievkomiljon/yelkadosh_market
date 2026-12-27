import React from 'react';
import { Minus, Plus } from 'lucide-react';

export interface QtyStepperProps {
  value: number;
  max?: number;
  min?: number;
  onChange: (next: number) => void;
  disabled?: boolean;
  fullWidth?: boolean;
  decrementLabel?: string;
  incrementLabel?: string;
}

export const QtyStepper: React.FC<QtyStepperProps> = ({
  value,
  max,
  min = 0,
  onChange,
  disabled = false,
  fullWidth = false,
  decrementLabel = 'Decrease quantity',
  incrementLabel = 'Increase quantity',
}) => {
  const canDecrement = !disabled && value > min;
  const canIncrement = !disabled && (max === undefined || value < max);

  return (
    <div
      className={[
        'inline-flex items-center justify-between rounded-xl border border-emerald-200 bg-brand-green-soft p-0.5',
        fullWidth ? 'w-full' : 'gap-1',
      ].join(' ')}
    >
      <button
        type="button"
        aria-label={decrementLabel}
        disabled={!canDecrement}
        onClick={() => onChange(Math.max(min, value - 1))}
        className="touch-target inline-flex h-[42px] w-[42px] items-center justify-center rounded-lg bg-white text-brand-green-hover shadow-sm transition-colors hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Minus className="h-4 w-4 stroke-[2.5]" />
      </button>
      <span
        data-testid="qty-value"
        className="min-w-[32px] text-center text-sm font-bold text-brand-ink tabular-nums"
      >
        {value}
      </span>
      <button
        type="button"
        aria-label={incrementLabel}
        disabled={!canIncrement}
        onClick={() => onChange(max !== undefined ? Math.min(max, value + 1) : value + 1)}
        className="touch-target inline-flex h-[42px] w-[42px] items-center justify-center rounded-lg bg-brand-green text-white shadow-sm transition-colors hover:bg-brand-green-hover disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Plus className="h-4 w-4 stroke-[2.5]" />
      </button>
    </div>
  );
};
