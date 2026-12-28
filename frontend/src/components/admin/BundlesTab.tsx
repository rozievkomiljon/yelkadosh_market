import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Edit3, Eye, EyeOff, Gift, Plus, Trash2 } from 'lucide-react';
import type { Bundle, BundlePayload } from '../../types';
import { api, ApiError } from '../../lib/api';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { formatSom } from '../../lib/format';
import { Badge, Button, Modal, Skeleton } from '../ui';

interface BundleFormState {
  title_uz: string;
  title_ru: string;
  desc_uz: string;
  desc_ru: string;
  bundle_price: number;
  sort_order: number;
  is_active: boolean;
  items: Array<{ product_id: number; quantity: number }>;
}

const EMPTY_FORM: BundleFormState = {
  title_uz: '',
  title_ru: '',
  desc_uz: '',
  desc_ru: '',
  bundle_price: 0,
  sort_order: 1,
  is_active: true,
  items: [],
};

export const BundlesTab: React.FC = () => {
  const { locale, t, pick } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Bundle | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Bundle | null>(null);
  const [form, setForm] = useState<BundleFormState>(EMPTY_FORM);
  const [reason, setReason] = useState('');
  const [formError, setFormError] = useState<string | null>(null);

  const { data: bundles = [], isLoading } = useQuery({
    queryKey: ['admin-bundles'],
    queryFn: () => api.getAdminBundles(),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['products', 'admin-bundle-picker'],
    queryFn: () => api.getProducts({}),
    staleTime: 60_000,
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin-bundles'] });
    void queryClient.invalidateQueries({ queryKey: ['bundles'] });
    void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
  };

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setReason('');
    setFormError(null);
    setModalOpen(true);
  };

  const openEdit = (bundle: Bundle) => {
    setEditing(bundle);
    setForm({
      title_uz: bundle.title_uz,
      title_ru: bundle.title_ru,
      desc_uz: bundle.desc_uz,
      desc_ru: bundle.desc_ru,
      bundle_price: bundle.bundle_price,
      sort_order: bundle.sort_order,
      is_active: bundle.is_active,
      items: bundle.items.map((i) => ({ product_id: i.product_id, quantity: i.quantity })),
    });
    setReason('');
    setFormError(null);
    setModalOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: BundlePayload }) =>
      id ? api.updateBundle(id, payload) : api.createBundle(payload),
    onSuccess: (_, vars) => {
      invalidateAll();
      setModalOpen(false);
      setEditing(null);
      showToast(vars.id ? t.bundles.updated : t.bundles.created, 'success');
    },
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : t.common.errorGeneric;
      setFormError(msg);
      showToast(msg, 'error');
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (bundle: Bundle) => api.updateBundle(bundle.id, { is_active: !bundle.is_active }),
    onSuccess: () => {
      invalidateAll();
      showToast(t.bundles.updated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteBundle(id),
    onSuccess: () => {
      invalidateAll();
      setDeleteTarget(null);
      showToast(t.bundles.deleted, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const handleSave = () => {
    if (!form.title_uz.trim() || !form.title_ru.trim()) {
      setFormError(t.common.errorGeneric);
      return;
    }
    if (form.items.length === 0) {
      setFormError(t.bundles.addItem);
      return;
    }
    const payload: BundlePayload = {
      title_uz: form.title_uz.trim(),
      title_ru: form.title_ru.trim(),
      desc_uz: form.desc_uz.trim(),
      desc_ru: form.desc_ru.trim(),
      bundle_price: Math.max(0, Math.round(form.bundle_price)),
      sort_order: form.sort_order,
      is_active: form.is_active,
      items: form.items,
      reason: reason.trim(),
    };
    saveMutation.mutate({ id: editing?.id, payload });
  };

  const setItem = (idx: number, patch: Partial<{ product_id: number; quantity: number }>) => {
    setForm((prev) => ({
      ...prev,
      items: prev.items.map((it, i) => (i === idx ? { ...it, ...patch } : it)),
    }));
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-green-soft text-brand-green">
            <Gift className="h-6 w-6" />
          </span>
          <div>
            <h2 className="font-display text-lg font-bold text-brand-ink">{t.bundles.adminTitle}</h2>
            <p className="text-sm text-brand-body">{t.bundles.adminSubtitle}</p>
          </div>
        </div>
        <Button leftIcon={<Plus className="h-4 w-4" />} onClick={openCreate} data-testid="bundle-new">
          {t.bundles.newBundle}
        </Button>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 2 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full rounded-2xl" />
          ))}
        </div>
      ) : bundles.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-brand-body">
          {t.bundles.empty}
        </p>
      ) : (
        <div className="space-y-3">
          {bundles.map((bundle) => (
            <div
              key={bundle.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="font-display font-bold text-brand-ink">
                    {pick(bundle.title_uz, bundle.title_ru)}
                  </p>
                  <Badge variant={bundle.is_active ? 'success' : 'neutral'}>
                    {bundle.is_active ? t.bundles.active : t.bundles.inactive}
                  </Badge>
                </div>
                <p className="mt-1 text-sm text-brand-body tabular-nums">
                  {formatSom(bundle.bundle_price, locale)} · {bundle.items.length} {t.bundles.items}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  leftIcon={bundle.is_active ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  onClick={() => toggleMutation.mutate(bundle)}
                >
                  {bundle.is_active ? t.bundles.inactive : t.bundles.active}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  leftIcon={<Edit3 className="h-4 w-4" />}
                  onClick={() => openEdit(bundle)}
                  data-testid={`bundle-edit-${bundle.id}`}
                >
                  {t.common.edit}
                </Button>
                <Button
                  variant="danger"
                  size="sm"
                  leftIcon={<Trash2 className="h-4 w-4" />}
                  onClick={() => setDeleteTarget(bundle)}
                >
                  {t.common.delete}
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create / Edit modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? t.bundles.editBundle : t.bundles.newBundle}
        size="lg"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setModalOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button isLoading={saveMutation.isPending} onClick={handleSave} data-testid="bundle-save">
              {t.common.save}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          {formError && (
            <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{formError}</p>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.titleUz}</span>
              <input
                value={form.title_uz}
                onChange={(e) => setForm((p) => ({ ...p, title_uz: e.target.value }))}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3"
              />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.titleRu}</span>
              <input
                value={form.title_ru}
                onChange={(e) => setForm((p) => ({ ...p, title_ru: e.target.value }))}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3"
              />
            </label>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.descUz}</span>
              <textarea
                value={form.desc_uz}
                onChange={(e) => setForm((p) => ({ ...p, desc_uz: e.target.value }))}
                rows={2}
                className="w-full rounded-xl border border-brand-border px-3 py-2"
              />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.descRu}</span>
              <textarea
                value={form.desc_ru}
                onChange={(e) => setForm((p) => ({ ...p, desc_ru: e.target.value }))}
                rows={2}
                className="w-full rounded-xl border border-brand-border px-3 py-2"
              />
            </label>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.bundlePrice}</span>
              <input
                type="number"
                min={0}
                value={form.bundle_price}
                onChange={(e) => setForm((p) => ({ ...p, bundle_price: Number(e.target.value || 0) }))}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 tabular-nums"
              />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-semibold text-brand-body">{t.bundles.sortOrder}</span>
              <input
                type="number"
                min={0}
                value={form.sort_order}
                onChange={(e) => setForm((p) => ({ ...p, sort_order: Number(e.target.value || 0) }))}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 tabular-nums"
              />
            </label>
            <label className="flex items-end gap-2 pb-2 text-sm font-semibold text-brand-body">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm((p) => ({ ...p, is_active: e.target.checked }))}
                className="h-4 w-4 rounded border-slate-300 text-brand-green"
              />
              {t.bundles.active}
            </label>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-sm font-semibold text-brand-body">{t.bundles.items}</span>
              <Button
                variant="outline"
                size="sm"
                leftIcon={<Plus className="h-4 w-4" />}
                onClick={() =>
                  setForm((p) => ({
                    ...p,
                    items: [...p.items, { product_id: products[0]?.id ?? 0, quantity: 1 }],
                  }))
                }
              >
                {t.bundles.addItem}
              </Button>
            </div>
            <div className="space-y-2">
              {form.items.map((item, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <select
                    value={item.product_id}
                    onChange={(e) => setItem(idx, { product_id: Number(e.target.value) })}
                    className="min-h-[44px] flex-1 rounded-xl border border-brand-border px-3 text-sm"
                  >
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>
                        {pick(p.name_uz, p.name_ru)}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={item.quantity}
                    onChange={(e) => setItem(idx, { quantity: Math.max(1, Number(e.target.value || 1)) })}
                    className="min-h-[44px] w-20 rounded-xl border border-brand-border px-3 tabular-nums"
                    aria-label={t.bundles.quantity}
                  />
                  <button
                    type="button"
                    onClick={() => setForm((p) => ({ ...p, items: p.items.filter((_, i) => i !== idx) }))}
                    className="rounded-lg p-2 text-red-500 hover:bg-red-50"
                    aria-label={t.common.delete}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <label className="block text-sm">
            <span className="mb-1 block font-semibold text-brand-body">{t.bundles.reason}</span>
            <input
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="min-h-[44px] w-full rounded-xl border border-brand-border px-3"
            />
          </label>
        </div>
      </Modal>

      {/* Delete confirmation */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={t.bundles.deleteConfirmTitle}
        description={t.bundles.deleteConfirmDesc}
        size="sm"
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              {t.common.cancel}
            </Button>
            <Button
              variant="danger"
              isLoading={deleteMutation.isPending}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {t.common.delete}
            </Button>
          </div>
        }
      >
        <p className="text-sm text-brand-body">{pick(deleteTarget?.title_uz, deleteTarget?.title_ru)}</p>
      </Modal>
    </div>
  );
};
