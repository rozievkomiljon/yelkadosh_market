import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Inbox, PackageCheck, ShoppingCart } from 'lucide-react';
import type { ProductRequest, ProductRequestStatus } from '../../types';
import { api, ApiError } from '../../lib/api';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { formatDateTimeUz } from '../../lib/format';
import { Badge, Button, Skeleton } from '../ui';

type StatusFilter = 'all' | ProductRequestStatus;

const STATUS_VARIANT: Record<ProductRequestStatus, 'info' | 'warning' | 'success'> = {
  new: 'info',
  ordered: 'warning',
  stocked: 'success',
};

export const RequestsTab: React.FC = () => {
  const { locale, t } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<StatusFilter>('all');

  const { data: requests = [], isLoading } = useQuery({
    queryKey: ['admin-product-requests', filter],
    queryFn: () => api.getAdminProductRequests(filter === 'all' ? '' : filter),
    refetchInterval: 30_000,
  });

  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: ProductRequestStatus }) =>
      api.updateProductRequest(id, { status }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['admin-product-requests'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
      showToast(t.productRequest.updated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const statusLabel = (status: ProductRequestStatus) => {
    if (status === 'new') return t.productRequest.statusNew;
    if (status === 'ordered') return t.productRequest.statusOrdered;
    return t.productRequest.statusStocked;
  };

  const filters: Array<{ value: StatusFilter; label: string }> = [
    { value: 'all', label: t.common.all },
    { value: 'new', label: t.productRequest.statusNew },
    { value: 'ordered', label: t.productRequest.statusOrdered },
    { value: 'stocked', label: t.productRequest.statusStocked },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-amber-soft text-brand-amber">
            <Inbox className="h-6 w-6" />
          </span>
          <div>
            <h2 className="font-display text-lg font-bold text-brand-ink">{t.productRequest.adminTitle}</h2>
            <p className="text-sm text-brand-body">{t.productRequest.adminSubtitle}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-1 rounded-xl border border-brand-border p-1">
          {filters.map((f) => (
            <button
              key={f.value}
              type="button"
              onClick={() => setFilter(f.value)}
              className={`min-h-[38px] rounded-lg px-3 text-xs font-semibold transition-colors ${
                filter === f.value ? 'bg-brand-ink text-white' : 'text-brand-body hover:text-brand-ink'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-2xl" />
          ))}
        </div>
      ) : requests.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-brand-body">
          {t.productRequest.empty}
        </p>
      ) : (
        <div className="space-y-3">
          {requests.map((req: ProductRequest) => (
            <div
              key={req.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card"
              data-testid={`request-row-${req.id}`}
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-display font-bold text-brand-ink">{req.query_text}</p>
                  <Badge variant={STATUS_VARIANT[req.status]}>{statusLabel(req.status)}</Badge>
                  <Badge variant="neutral">
                    {t.productRequest.countLabel}: {req.count}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-brand-body">
                  {req.customer_name || req.customer_phone
                    ? `${t.productRequest.customerLabel}: ${req.customer_name || '—'} ${req.customer_phone || ''}`
                    : t.productRequest.noContact}
                  {' · '}
                  {formatDateTimeUz(req.created_at, locale)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                {req.status !== 'ordered' && req.status !== 'stocked' && (
                  <Button
                    variant="outline"
                    size="sm"
                    leftIcon={<ShoppingCart className="h-4 w-4" />}
                    isLoading={statusMutation.isPending}
                    onClick={() => statusMutation.mutate({ id: req.id, status: 'ordered' })}
                  >
                    {t.productRequest.markOrdered}
                  </Button>
                )}
                {req.status !== 'stocked' && (
                  <Button
                    variant="outline"
                    size="sm"
                    leftIcon={<PackageCheck className="h-4 w-4" />}
                    isLoading={statusMutation.isPending}
                    onClick={() => statusMutation.mutate({ id: req.id, status: 'stocked' })}
                  >
                    {t.productRequest.markStocked}
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
