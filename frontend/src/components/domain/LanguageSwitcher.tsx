import React from 'react';
import { useI18n } from '../../i18n';
import type { Locale } from '../../types';

export const LanguageSwitcher: React.FC<{ className?: string }> = ({ className = '' }) => {
  const { locale, setLocale } = useI18n();

  const handleSelect = (next: Locale) => {
    setLocale(next);
  };

  return (
    <div
      className={`inline-flex items-center rounded-xl border border-brand-border bg-brand-surface p-0.5 ${className}`}
      role="group"
      aria-label="Language"
    >
      {(['uz', 'ru'] as const).map((code) => {
        const active = locale === code;
        return (
          <button
            key={code}
            type="button"
            onClick={() => handleSelect(code)}
            aria-pressed={active}
            className={[
              'min-h-[40px] min-w-[40px] rounded-lg px-2.5 text-xs font-bold uppercase tracking-wide transition-all',
              active
                ? 'bg-white text-brand-ink shadow-sm border border-brand-border'
                : 'text-slate-500 hover:text-brand-ink border border-transparent',
            ].join(' ')}
          >
            {code}
          </button>
        );
      })}
    </div>
  );
};
