import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { CheckCircle2, PackageSearch, Send } from 'lucide-react';
import { api, ApiError } from '../../lib/api';
import { useI18n } from '../../i18n';
import { Button } from '../ui';

interface ProductRequestCardProps {
  initialQuery?: string;
}

export const ProductRequestCard: React.FC<ProductRequestCardProps> = ({ initialQuery = '' }) => {
  const { t } = useI18n();
  const [query, setQuery] = useState(initialQuery);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      api.createProductRequest({
        query_text: query.trim(),
        customer_name: name.trim() || undefined,
        customer_phone: phone.trim() || undefined,
      }),
    onSuccess: () => {
      setSubmitted(true);
      setError(null);
    },
    onError: (err) => {
      setError(err instanceof ApiError ? err.message : t.productRequest.errorGeneric);
    },
  });

  if (submitted) {
    return (
      <div
        className="rounded-3xl border border-emerald-200 bg-brand-green-soft px-6 py-10 text-center"
        data-testid="product-request-success"
      >
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-green text-white">
          <CheckCircle2 className="h-7 w-7" />
        </div>
        <h2 className="font-display text-lg font-bold text-brand-ink">{t.productRequest.successTitle}</h2>
        <p className="mt-1.5 text-sm text-brand-body">{t.productRequest.successDesc}</p>
      </div>
    );
  }

  return (
    <div
      className="rounded-3xl border border-dashed border-brand-green/40 bg-white px-6 py-10 text-center shadow-card"
      data-testid="product-request-card"
    >
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
        <PackageSearch className="h-7 w-7" />
      </div>
      <h2 className="font-display text-lg font-bold text-brand-ink">{t.productRequest.emptyTitle}</h2>
      <p className="mx-auto mt-1.5 max-w-md text-sm text-brand-body">{t.productRequest.emptyDesc}</p>

      <form
        className="mx-auto mt-6 max-w-md space-y-3 text-left"
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim().length >= 2) {
            setError(null);
            mutation.mutate();
          }
        }}
      >
        <label className="block text-sm">
          <span className="mb-1 block font-semibold text-brand-body">{t.productRequest.queryLabel}</span>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.productRequest.queryPlaceholder}
            required
            minLength={2}
            maxLength={200}
            data-testid="product-request-query"
            className="min-h-[46px] w-full rounded-xl border border-brand-border bg-brand-surface px-3.5 text-sm focus:border-brand-green focus:bg-white focus:outline-none"
          />
        </label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block text-sm">
            <span className="mb-1 block font-semibold text-brand-body">{t.productRequest.nameLabel}</span>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t.productRequest.namePlaceholder}
              maxLength={150}
              className="min-h-[46px] w-full rounded-xl border border-brand-border bg-brand-surface px-3.5 text-sm focus:border-brand-green focus:bg-white focus:outline-none"
            />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block font-semibold text-brand-body">{t.productRequest.phoneLabel}</span>
            <input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder={t.productRequest.phonePlaceholder}
              maxLength={32}
              inputMode="tel"
              className="min-h-[46px] w-full rounded-xl border border-brand-border bg-brand-surface px-3.5 text-sm focus:border-brand-green focus:bg-white focus:outline-none"
            />
          </label>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <Button
          type="submit"
          fullWidth
          isLoading={mutation.isPending}
          disabled={query.trim().length < 2}
          leftIcon={<Send className="h-4 w-4" />}
          data-testid="product-request-submit"
        >
          {mutation.isPending ? t.productRequest.submitting : t.productRequest.submitBtn}
        </Button>
      </form>
    </div>
  );
};
