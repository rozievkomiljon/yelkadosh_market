import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { Locale } from '../types';
import { uz, type TranslationSchema } from './uz';
import { ru } from './ru';

const LOCALE_STORAGE_KEY = 'ym_locale';

interface I18nContextValue {
  locale: Locale;
  setLocale: (next: Locale) => void;
  t: TranslationSchema;
  pick: (uzValue?: string | null, ruValue?: string | null) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function getStoredLocale(): Locale {
  if (typeof window === 'undefined') return 'uz';
  const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);
  return stored === 'ru' ? 'ru' : 'uz';
}

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [locale, setLocaleState] = useState<Locale>(() => getStoredLocale());

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
      document.documentElement.lang = next;
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const t = locale === 'ru' ? ru : uz;

  const pick = useCallback(
    (uzValue?: string | null, ruValue?: string | null): string => {
      if (locale === 'ru') {
        return ruValue?.trim() || uzValue?.trim() || '';
      }
      return uzValue?.trim() || ruValue?.trim() || '';
    },
    [locale],
  );

  const value = useMemo<I18nContextValue>(
    () => ({ locale, setLocale, t, pick }),
    [locale, setLocale, t, pick],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
};

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error('useI18n must be used within I18nProvider');
  }
  return ctx;
}
