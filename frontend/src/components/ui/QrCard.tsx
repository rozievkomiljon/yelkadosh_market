import React from 'react';
import { QRCodeSVG } from 'qrcode.react';

export interface QrCardProps {
  value: string;
  code: string;
  title?: string;
  subtitle?: string;
  badge?: React.ReactNode;
  size?: number;
  variant?: 'light' | 'dark';
}

export const QrCard: React.FC<QrCardProps> = ({
  value,
  code,
  title,
  subtitle,
  badge,
  size = 176,
  variant = 'light',
}) => {
  const isDark = variant === 'dark';

  return (
    <div
      className={[
        'rounded-2xl border p-5 text-center shadow-card',
        isDark
          ? 'border-slate-700 bg-gradient-to-br from-brand-ink via-slate-900 to-emerald-950 text-white'
          : 'border-brand-border bg-white text-brand-ink',
      ].join(' ')}
    >
      <div className="flex items-center justify-between gap-2 mb-4">
        <div className="text-left">
          {title && (
            <p className={`font-display text-sm font-bold ${isDark ? 'text-white' : 'text-brand-ink'}`}>
              {title}
            </p>
          )}
          <p
            className={`mt-0.5 font-mono text-base font-bold tracking-wide tabular-nums ${
              isDark ? 'text-emerald-300' : 'text-brand-green-hover'
            }`}
          >
            {code}
          </p>
        </div>
        {badge}
      </div>

      <div className="mx-auto inline-flex items-center justify-center rounded-2xl bg-white p-3.5 border border-slate-200 shadow-sm">
        <QRCodeSVG
          value={value}
          size={size}
          bgColor="#FFFFFF"
          fgColor="#0F172A"
          level="M"
        />
      </div>

      {subtitle && (
        <p className={`mt-3 text-xs leading-relaxed ${isDark ? 'text-slate-300' : 'text-brand-body'}`}>
          {subtitle}
        </p>
      )}
    </div>
  );
};
