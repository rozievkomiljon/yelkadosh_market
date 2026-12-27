import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Edit3,
  Eye,
  EyeOff,
  Image as ImageIcon,
  Plus,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import type { Banner, BannerPayload } from '../../types';
import { api, ApiError } from '../../lib/api';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { formatDateTimeUz } from '../../lib/format';
import { Badge, Button, Modal, Skeleton } from '../ui';
import { isDarkHexColor } from '../domain/HeroBannerCarousel';

const COLOR_SWATCHES = ['#ECFDF5', '#FEF3C7', '#0F172A', '#EFF6FF', '#FFF1F2', '#F5F3FF'];

interface BannerFormState {
  title_uz: string;
  title_ru: string;
  subtitle_uz: string;
  subtitle_ru: string;
  cta_text_uz: string;
  cta_text_ru: string;
  cta_url: string;
  bg_color: string;
  desktop_image: string;
  mobile_image: string;
  starts_at: string;
  ends_at: string;
  sort_order: number;
  is_active: boolean;
}

const EMPTY_FORM: BannerFormState = {
  title_uz: '',
  title_ru: '',
  subtitle_uz: '',
  subtitle_ru: '',
  cta_text_uz: "Katalogga o'tish",
  cta_text_ru: 'Перейти в каталог',
  cta_url: '/catalog',
  bg_color: '#ECFDF5',
  desktop_image: '',
  mobile_image: '',
  starts_at: '',
  ends_at: '',
  sort_order: 1,
  is_active: true,
};

function toDatetimeLocal(iso: string | null): string {
  if (!iso) return '';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return '';
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function getBannerStatus(banner: Banner): 'active' | 'inactive' | 'scheduled' | 'expired' {
  if (!banner.is_active) return 'inactive';
  const now = Date.now();
  if (banner.starts_at && new Date(banner.starts_at).getTime() > now) return 'scheduled';
  if (banner.ends_at && new Date(banner.ends_at).getTime() < now) return 'expired';
  return 'active';
}

export const BannersTab: React.FC = () => {
  const { locale, t, pick } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [modalOpen, setModalOpen] = useState(false);
  const [editingBanner, setEditingBanner] = useState<Banner | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Banner | null>(null);
  const [form, setForm] = useState<BannerFormState>(EMPTY_FORM);
  const [desktopFile, setDesktopFile] = useState<File | null>(null);
  const [mobileFile, setMobileFile] = useState<File | null>(null);
  const [desktopPreviewUrl, setDesktopPreviewUrl] = useState<string>('');
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!desktopFile) {
      setDesktopPreviewUrl('');
      return;
    }
    const url = URL.createObjectURL(desktopFile);
    setDesktopPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [desktopFile]);

  const { data: banners = [], isLoading } = useQuery({
    queryKey: ['admin-banners'],
    queryFn: () => api.getAdminBanners(),
  });

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin-banners'] });
    void queryClient.invalidateQueries({ queryKey: ['banners'] });
    void queryClient.invalidateQueries({ queryKey: ['admin-audit-logs'] });
  };

  const saveMutation = useMutation({
    mutationFn: ({ id, payload }: { id?: number; payload: BannerPayload }) =>
      id ? api.updateBanner(id, payload) : api.createBanner(payload),
    onSuccess: (_, vars) => {
      invalidateAll();
      setModalOpen(false);
      setEditingBanner(null);
      setDesktopFile(null);
      setMobileFile(null);
      showToast(vars.id ? t.banners.updated : t.banners.created, 'success');
    },
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : t.common.errorGeneric;
      setFormError(msg);
      showToast(msg, 'error');
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (banner: Banner) => api.updateBanner(banner.id, { is_active: !banner.is_active }),
    onSuccess: () => {
      invalidateAll();
      showToast(t.banners.updated, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteBanner(id),
    onSuccess: () => {
      invalidateAll();
      setDeleteTarget(null);
      showToast(t.banners.deleted, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const reorderMutation = useMutation({
    mutationFn: (orderedIds: number[]) => api.reorderBanners(orderedIds),
    onSuccess: () => {
      invalidateAll();
      showToast(t.banners.reordered, 'success');
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : t.common.errorGeneric, 'error'),
  });

  const openCreate = () => {
    setEditingBanner(null);
    setForm({
      ...EMPTY_FORM,
      sort_order: banners.length + 1,
    });
    setDesktopFile(null);
    setMobileFile(null);
    setFormError(null);
    setModalOpen(true);
  };

  const openEdit = (banner: Banner) => {
    setEditingBanner(banner);
    setForm({
      title_uz: banner.title_uz,
      title_ru: banner.title_ru,
      subtitle_uz: banner.subtitle_uz || '',
      subtitle_ru: banner.subtitle_ru || '',
      cta_text_uz: banner.cta_text_uz || '',
      cta_text_ru: banner.cta_text_ru || '',
      cta_url: banner.cta_url || '/catalog',
      bg_color: banner.bg_color || '#ECFDF5',
      desktop_image: banner.desktop_image || '',
      mobile_image: banner.mobile_image || '',
      starts_at: toDatetimeLocal(banner.starts_at),
      ends_at: toDatetimeLocal(banner.ends_at),
      sort_order: banner.sort_order,
      is_active: banner.is_active,
    });
    setDesktopFile(null);
    setMobileFile(null);
    setFormError(null);
    setModalOpen(true);
  };

  const handleMove = (index: number, direction: -1 | 1) => {
    const nextIndex = index + direction;
    if (nextIndex < 0 || nextIndex >= banners.length) return;
    const ids = banners.map((b) => b.id);
    const [moved] = ids.splice(index, 1);
    ids.splice(nextIndex, 0, moved);
    reorderMutation.mutate(ids);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!form.title_uz.trim() || !form.title_ru.trim()) {
      setFormError(t.common.required);
      return;
    }
    const payload: BannerPayload = {
      title_uz: form.title_uz.trim(),
      title_ru: form.title_ru.trim(),
      subtitle_uz: form.subtitle_uz.trim(),
      subtitle_ru: form.subtitle_ru.trim(),
      cta_text_uz: form.cta_text_uz.trim(),
      cta_text_ru: form.cta_text_ru.trim(),
      cta_url: form.cta_url.trim() || '/catalog',
      bg_color: form.bg_color.trim() || '#ECFDF5',
      desktop_image: form.desktop_image.trim(),
      mobile_image: form.mobile_image.trim(),
      sort_order: Number(form.sort_order) || 1,
      is_active: form.is_active,
      starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
      ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      desktop_image_file: desktopFile,
      mobile_image_file: mobileFile,
    };
    saveMutation.mutate({ id: editingBanner?.id, payload });
  };

  const previewDark = isDarkHexColor(form.bg_color);
  const previewImg = desktopPreviewUrl || form.desktop_image || form.mobile_image;

  return (
    <div className="space-y-5" data-testid="admin-banners-tab">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div>
          <h2 className="font-display text-lg font-extrabold text-brand-ink">{t.banners.title}</h2>
          <p className="text-xs text-brand-body sm:text-sm">{t.banners.subtitle}</p>
        </div>
        <Button leftIcon={<Plus className="h-4 w-4" />} onClick={openCreate}>
          {t.banners.newBanner}
        </Button>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full rounded-2xl" />
          ))}
        </div>
      ) : banners.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-slate-300 bg-white px-6 py-14 text-center">
          <ImageIcon className="mx-auto mb-3 h-10 w-10 text-slate-300" />
          <p className="text-sm font-semibold text-brand-body">{t.banners.empty}</p>
          <Button className="mt-4" size="sm" onClick={openCreate}>
            {t.banners.newBanner}
          </Button>
        </div>
      ) : (
        <div className="space-y-3">
          {banners.map((banner, idx) => {
            const statusKey = getBannerStatus(banner);
            const dark = isDarkHexColor(banner.bg_color);
            const statusBadge =
              statusKey === 'active' ? (
                <Badge variant="success">{t.banners.statusActive}</Badge>
              ) : statusKey === 'scheduled' ? (
                <Badge variant="info">{t.banners.statusScheduled}</Badge>
              ) : statusKey === 'expired' ? (
                <Badge variant="warning">{t.banners.statusExpired}</Badge>
              ) : (
                <Badge variant="neutral">{t.banners.statusInactive}</Badge>
              );

            return (
              <div
                key={banner.id}
                data-testid={`admin-banner-row-${banner.id}`}
                className="flex flex-col gap-4 rounded-2xl border border-brand-border bg-white p-4 shadow-card sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 items-center gap-4">
                  <div
                    className="flex h-20 w-32 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-brand-border"
                    style={{ backgroundColor: banner.bg_color || '#ECFDF5' }}
                  >
                    {banner.desktop_image || banner.mobile_image ? (
                      <img
                        src={banner.desktop_image || banner.mobile_image}
                        alt={pick(banner.title_uz, banner.title_ru)}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <span className={`px-2 text-center text-[10px] font-bold ${dark ? 'text-white' : 'text-brand-ink'}`}>
                        {pick(banner.title_uz, banner.title_ru).slice(0, 22)}
                      </span>
                    )}
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-bold text-slate-600 tabular-nums">
                        #{idx + 1}
                      </span>
                      {statusBadge}
                      <span className="font-mono text-[11px] text-slate-500">{banner.cta_url}</span>
                    </div>
                    <h3 className="mt-1 truncate font-display text-base font-bold text-brand-ink">
                      {banner.title_uz}
                    </h3>
                    <p className="truncate text-xs text-brand-body">{banner.title_ru}</p>
                    {(banner.starts_at || banner.ends_at) && (
                      <p className="mt-1 text-[11px] text-slate-500 tabular-nums">
                        {banner.starts_at ? formatDateTimeUz(banner.starts_at, locale) : '—'} →{' '}
                        {banner.ends_at ? formatDateTimeUz(banner.ends_at, locale) : '∞'}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 sm:shrink-0">
                  <button
                    type="button"
                    disabled={idx === 0 || reorderMutation.isPending}
                    onClick={() => handleMove(idx, -1)}
                    aria-label={t.banners.moveUp}
                    className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-brand-border text-brand-body hover:bg-slate-50 disabled:opacity-35"
                  >
                    <ArrowUp className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === banners.length - 1 || reorderMutation.isPending}
                    onClick={() => handleMove(idx, 1)}
                    aria-label={t.banners.moveDown}
                    className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-brand-border text-brand-body hover:bg-slate-50 disabled:opacity-35"
                  >
                    <ArrowDown className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleMutation.mutate(banner)}
                    aria-label={banner.is_active ? t.banners.statusInactive : t.banners.statusActive}
                    data-testid={`toggle-banner-${banner.id}`}
                    className={`inline-flex h-10 items-center gap-1.5 rounded-xl border px-3 text-xs font-bold transition-colors ${
                      banner.is_active
                        ? 'border-emerald-200 bg-brand-green-soft text-emerald-800 hover:bg-emerald-100'
                        : 'border-brand-border bg-slate-50 text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {banner.is_active ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                    <span>{banner.is_active ? t.banners.statusActive : t.banners.statusInactive}</span>
                  </button>
                  <Button
                    variant="outline"
                    size="sm"
                    leftIcon={<Edit3 className="h-3.5 w-3.5" />}
                    onClick={() => openEdit(banner)}
                  >
                    {locale === 'ru' ? 'Изм.' : 'Tahrir'}
                  </Button>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(banner)}
                    aria-label={t.common.remove}
                    className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-red-200 bg-red-50 text-brand-danger hover:bg-red-100"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit Modal with Live Preview */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingBanner ? t.banners.editBanner : t.banners.newBanner}
        size="xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Live Preview */}
          <div className="space-y-1.5">
            <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
              {t.banners.livePreview}
            </p>
            <div
              data-testid="banner-live-preview"
              className="grid grid-cols-1 items-center gap-4 rounded-2xl border border-brand-border p-5 sm:grid-cols-12"
              style={{ backgroundColor: form.bg_color || '#ECFDF5' }}
            >
              <div className="sm:col-span-7">
                <span
                  className={`inline-flex items-center gap-1 rounded-pill px-2.5 py-0.5 text-[10px] font-bold ${
                    previewDark ? 'bg-white/15 text-emerald-200' : 'bg-white/80 text-brand-green-hover'
                  }`}
                >
                  <Sparkles className="h-3 w-3" />
                  Yelkadosh Market
                </span>
                <h3
                  className={`mt-2 font-display text-lg font-extrabold leading-snug sm:text-xl ${
                    previewDark ? 'text-white' : 'text-brand-ink'
                  }`}
                >
                  {pick(form.title_uz, form.title_ru) || t.banners.titleUz}
                </h3>
                {(form.subtitle_uz || form.subtitle_ru) && (
                  <p
                    className={`mt-1 line-clamp-2 text-xs ${
                      previewDark ? 'text-slate-200' : 'text-brand-body'
                    }`}
                  >
                    {pick(form.subtitle_uz, form.subtitle_ru)}
                  </p>
                )}
                <span
                  className={`mt-3 inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-bold ${
                    previewDark ? 'bg-brand-amber text-brand-ink' : 'bg-brand-green text-white'
                  }`}
                >
                  {pick(form.cta_text_uz, form.cta_text_ru) || t.home.heroCtaCatalog}
                  <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </div>
              {previewImg && (
                <div className="sm:col-span-5">
                  <img
                    src={previewImg}
                    alt="Preview"
                    className="h-28 w-full rounded-xl object-cover shadow-sm sm:h-32"
                  />
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.titleUz} *
              </label>
              <input
                type="text"
                required
                value={form.title_uz}
                onChange={(e) => setForm((f) => ({ ...f, title_uz: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.titleRu} *
              </label>
              <input
                type="text"
                required
                value={form.title_ru}
                onChange={(e) => setForm((f) => ({ ...f, title_ru: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.subtitleUz}
              </label>
              <input
                type="text"
                value={form.subtitle_uz}
                onChange={(e) => setForm((f) => ({ ...f, subtitle_uz: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.subtitleRu}
              </label>
              <input
                type="text"
                value={form.subtitle_ru}
                onChange={(e) => setForm((f) => ({ ...f, subtitle_ru: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.ctaTextUz}
              </label>
              <input
                type="text"
                value={form.cta_text_uz}
                onChange={(e) => setForm((f) => ({ ...f, cta_text_uz: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.ctaTextRu}
              </label>
              <input
                type="text"
                value={form.cta_text_ru}
                onChange={(e) => setForm((f) => ({ ...f, cta_text_ru: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.ctaUrl}
              </label>
              <input
                type="text"
                value={form.cta_url}
                onChange={(e) => setForm((f) => ({ ...f, cta_url: e.target.value }))}
                placeholder="/catalog?is_flash_sale=true"
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 font-mono text-sm focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.bgColor}
              </label>
              <div className="flex items-center gap-2">
                {COLOR_SWATCHES.map((swatch) => (
                  <button
                    key={swatch}
                    type="button"
                    onClick={() => setForm((f) => ({ ...f, bg_color: swatch }))}
                    aria-label={swatch}
                    className={`h-8 w-8 rounded-lg border-2 transition ${
                      form.bg_color.toUpperCase() === swatch ? 'border-brand-green scale-105' : 'border-slate-200'
                    }`}
                    style={{ backgroundColor: swatch }}
                  />
                ))}
                <input
                  type="text"
                  value={form.bg_color}
                  onChange={(e) => setForm((f) => ({ ...f, bg_color: e.target.value }))}
                  className="min-h-[38px] w-24 rounded-lg border border-brand-border px-2 font-mono text-xs uppercase"
                />
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="flex cursor-pointer flex-col gap-1 rounded-xl border border-dashed border-brand-border bg-brand-surface p-3 text-xs font-semibold text-brand-body hover:border-brand-green">
              <span className="inline-flex items-center gap-1.5 text-brand-ink">
                <Upload className="h-3.5 w-3.5 text-brand-green" />
                {t.banners.desktopImage}
              </span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => setDesktopFile(e.target.files?.[0] ?? null)}
                className="text-[11px]"
              />
              {desktopFile && <span className="text-emerald-700">{desktopFile.name}</span>}
            </label>

            <label className="flex cursor-pointer flex-col gap-1 rounded-xl border border-dashed border-brand-border bg-brand-surface p-3 text-xs font-semibold text-brand-body hover:border-brand-green">
              <span className="inline-flex items-center gap-1.5 text-brand-ink">
                <Upload className="h-3.5 w-3.5 text-brand-green" />
                {t.banners.mobileImage}
              </span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => setMobileFile(e.target.files?.[0] ?? null)}
                className="text-[11px]"
              />
              {mobileFile && <span className="text-emerald-700">{mobileFile.name}</span>}
            </label>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.startsAt}
              </label>
              <input
                type="datetime-local"
                value={form.starts_at}
                onChange={(e) => setForm((f) => ({ ...f, starts_at: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-xs focus:border-brand-green focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.banners.endsAt}
              </label>
              <input
                type="datetime-local"
                value={form.ends_at}
                onChange={(e) => setForm((f) => ({ ...f, ends_at: e.target.value }))}
                className="min-h-[42px] w-full rounded-xl border border-brand-border px-3 text-xs focus:border-brand-green focus:outline-none"
              />
            </div>
            <div className="flex items-end">
              <label className="flex min-h-[42px] w-full cursor-pointer items-center gap-2 rounded-xl border border-brand-border bg-brand-surface px-3 text-sm font-semibold text-brand-ink">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setForm((f) => ({ ...f, is_active: e.target.checked }))}
                  className="h-4 w-4 rounded border-slate-300 text-brand-green focus:ring-brand-green"
                />
                <span>{t.banners.isActive}</span>
              </label>
            </div>
          </div>

          {formError && <p className="text-xs font-semibold text-brand-danger">{formError}</p>}

          <div className="flex justify-end gap-2 border-t border-brand-border pt-3">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button type="submit" isLoading={saveMutation.isPending}>
              {t.common.save}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={t.banners.deleteConfirmTitle}
        size="sm"
      >
        <div className="space-y-4">
          <p className="text-sm text-brand-body">{t.banners.deleteConfirmDesc}</p>
          {deleteTarget && (
            <p className="rounded-xl bg-slate-50 px-3 py-2 text-sm font-bold text-brand-ink">
              {pick(deleteTarget.title_uz, deleteTarget.title_ru)}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              {t.common.cancel}
            </Button>
            <Button
              variant="danger"
              isLoading={deleteMutation.isPending}
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
            >
              {t.common.remove}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
