import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Barcode,
  CheckCircle2,
  FileSpreadsheet,
  Plus,
  Trash2,
  Truck,
  Upload,
} from 'lucide-react';
import type { CatalogImportResult, GoodsReceiptItem, Product } from '../../types';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { useAuth } from '../../lib/auth';
import { api, ApiError } from '../../lib/api';
import { formatDateUz, formatSom } from '../../lib/format';
import { Badge, Button, Modal } from '../ui';

interface DraftRow extends GoodsReceiptItem {
  key: string;
}

function defaultExpiryIso(daysAhead = 30): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + daysAhead);
  return dt.toISOString().slice(0, 10);
}

export const ProcurementTab: React.FC = () => {
  const { isOwner } = useAuth();
  const { locale, t, pick } = useI18n();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [receiptModalOpen, setReceiptModalOpen] = useState(false);
  const [supplierModalOpen, setSupplierModalOpen] = useState(false);
  const [importModalOpen, setImportModalOpen] = useState(false);

  // Draft receipt form state
  const [supplierId, setSupplierId] = useState<string>('');
  const [invoiceNumber, setInvoiceNumber] = useState('');
  const [note, setNote] = useState('');
  const [barcodeInput, setBarcodeInput] = useState('');
  const [manualProductId, setManualProductId] = useState<string>('');
  const [draftRows, setDraftRows] = useState<DraftRow[]>([]);

  // Supplier form state
  const [supName, setSupName] = useState('');
  const [supPhone, setSupPhone] = useState('');
  const [supContact, setSupContact] = useState('');
  const [supAddress, setSupAddress] = useState('');

  // Import modal state
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<CatalogImportResult | null>(null);

  const { data: suppliers = [] } = useQuery({
    queryKey: ['admin-suppliers'],
    queryFn: () => api.getSuppliers(),
  });

  const { data: receipts = [], isLoading: receiptsLoading } = useQuery({
    queryKey: ['admin-goods-receipts'],
    queryFn: () => api.getGoodsReceipts(),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['catalog-products-all'],
    queryFn: () => api.getProducts({}),
    enabled: receiptModalOpen,
  });

  const addProductRow = (product: Product) => {
    setDraftRows((prev) => {
      const existing = prev.find((row) => row.product_id === product.id);
      if (existing) {
        return prev.map((row) =>
          row.product_id === product.id ? { ...row, quantity: row.quantity + 1 } : row,
        );
      }
      return [
        ...prev,
        {
          key: `${product.id}-${Date.now()}`,
          product_id: product.id,
          product_name_uz: product.name_uz,
          product_name_ru: product.name_ru,
          product_barcode: product.barcode,
          product_unit: product.unit_label,
          quantity: 1,
          cost_price: Math.max(100, Math.round(product.price * 0.7)),
          expiry_date: defaultExpiryIso(30),
          batch_code: '',
        },
      ];
    });
  };

  const handleBarcodeLookup = async () => {
    const code = barcodeInput.trim();
    if (!code) return;
    try {
      const product = await api.lookupProductByBarcode(code);
      addProductRow(product);
      setBarcodeInput('');
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : t.procurement.barcodeNotFound;
      showToast(msg, 'error');
    }
  };

  const createSupplierMutation = useMutation({
    mutationFn: () =>
      api.createSupplier({
        name: supName.trim(),
        phone: supPhone.trim(),
        contact_person: supContact.trim(),
        address: supAddress.trim(),
      }),
    onSuccess: (created) => {
      showToast(t.procurement.supplierCreated, 'success');
      setSupplierId(String(created.id));
      setSupName('');
      setSupPhone('');
      setSupContact('');
      setSupAddress('');
      setSupplierModalOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['admin-suppliers'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const createReceiptMutation = useMutation({
    mutationFn: () =>
      api.createGoodsReceipt({
        supplier_id: Number(supplierId),
        invoice_number: invoiceNumber.trim(),
        note: note.trim(),
        items: draftRows.map((row) => ({
          product_id: row.product_id,
          quantity: Number(row.quantity),
          cost_price: Number(row.cost_price),
          expiry_date: row.expiry_date,
          batch_code: row.batch_code || '',
        })),
      }),
    onSuccess: () => {
      showToast(t.procurement.draftSaved, 'success');
      setReceiptModalOpen(false);
      setDraftRows([]);
      setInvoiceNumber('');
      setNote('');
      void queryClient.invalidateQueries({ queryKey: ['admin-goods-receipts'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const postReceiptMutation = useMutation({
    mutationFn: (receiptId: number) => api.postGoodsReceipt(receiptId),
    onSuccess: () => {
      showToast(t.procurement.postedSuccess, 'success');
      void queryClient.invalidateQueries({ queryKey: ['admin-goods-receipts'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-alerts'] });
      void queryClient.invalidateQueries({ queryKey: ['catalog-products-all'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const importDryRunMutation = useMutation({
    mutationFn: (file: File) => api.importCatalogFile(file, 'dry_run'),
    onSuccess: (res) => setImportPreview(res),
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const importCommitMutation = useMutation({
    mutationFn: (file: File) => api.importCatalogFile(file, 'commit'),
    onSuccess: () => {
      showToast(t.procurement.importCommitted, 'success');
      setImportModalOpen(false);
      setImportFile(null);
      setImportPreview(null);
      void queryClient.invalidateQueries({ queryKey: ['catalog-products-all'] });
      void queryClient.invalidateQueries({ queryKey: ['admin-alerts'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const draftTotal = draftRows.reduce(
    (sum, row) => sum + Number(row.quantity || 0) * Number(row.cost_price || 0),
    0,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
        <div>
          <h2 className="font-display text-lg font-extrabold text-brand-ink">
            {t.procurement.title}
          </h2>
          <p className="text-xs text-brand-body">{t.procurement.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isOwner && (
            <Button
              variant="outline"
              size="sm"
              leftIcon={<FileSpreadsheet className="h-4 w-4" />}
              onClick={() => {
                setImportPreview(null);
                setImportFile(null);
                setImportModalOpen(true);
              }}
            >
              {t.procurement.importBtn}
            </Button>
          )}
          <Button
            variant="outline"
            size="sm"
            leftIcon={<Truck className="h-4 w-4" />}
            onClick={() => setSupplierModalOpen(true)}
          >
            {t.procurement.newSupplier}
          </Button>
          <Button
            size="sm"
            leftIcon={<Plus className="h-4 w-4" />}
            onClick={() => {
              if (!supplierId && suppliers.length > 0) setSupplierId(String(suppliers[0].id));
              setReceiptModalOpen(true);
            }}
          >
            {t.procurement.newReceipt}
          </Button>
        </div>
      </div>

      {/* Receipts list */}
      <div className="overflow-x-auto rounded-2xl border border-brand-border bg-white shadow-card">
        <table className="w-full min-w-[700px] text-left text-sm">
          <thead className="border-b border-brand-border bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Kod</th>
              <th className="px-4 py-3">{t.procurement.supplierLabel}</th>
              <th className="px-4 py-3">{t.procurement.invoiceLabel}</th>
              <th className="px-4 py-3 text-right">{t.procurement.totalCost}</th>
              <th className="px-4 py-3">Holat</th>
              <th className="px-4 py-3">Sana</th>
              <th className="px-4 py-3 text-right">Amal</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-brand-border">
            {receiptsLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-sm text-slate-500">
                  ...
                </td>
              </tr>
            ) : receipts.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                  {t.procurement.emptyReceipts}
                </td>
              </tr>
            ) : (
              receipts.map((rc) => (
                <tr key={rc.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-mono font-bold text-brand-ink">{rc.code}</td>
                  <td className="px-4 py-3 font-medium text-brand-ink">
                    {rc.supplier_name}
                    <span className="ml-2 text-xs text-slate-400">
                      ({rc.items.length} {t.procurement.itemsCount})
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{rc.invoice_number || '—'}</td>
                  <td className="px-4 py-3 text-right font-semibold tabular-nums text-brand-ink">
                    {formatSom(rc.total_cost, locale)}
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={rc.status === 'posted' ? 'success' : 'warning'}>
                      {rc.status === 'posted' ? t.procurement.statusPosted : t.procurement.statusDraft}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500 tabular-nums">
                    {formatDateUz(rc.created_at, locale)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {rc.status === 'draft' ? (
                      <Button
                        size="sm"
                        isLoading={postReceiptMutation.isPending}
                        leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
                        onClick={() => postReceiptMutation.mutate(rc.id)}
                      >
                        {t.procurement.postReceipt}
                      </Button>
                    ) : (
                      <span className="text-xs font-medium text-emerald-700">
                        {rc.posted_by_name || '✓'}
                      </span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Create Receipt Modal */}
      <Modal
        open={receiptModalOpen}
        onClose={() => setReceiptModalOpen(false)}
        title={t.procurement.newReceipt}
        size="xl"
        footer={
          <div className="flex w-full items-center justify-between gap-3">
            <div className="text-sm font-bold text-brand-ink tabular-nums">
              {t.procurement.totalCost}: {formatSom(draftTotal, locale)}
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setReceiptModalOpen(false)}>
                {t.common.cancel}
              </Button>
              <Button
                disabled={!supplierId || draftRows.length === 0}
                isLoading={createReceiptMutation.isPending}
                onClick={() => createReceiptMutation.mutate()}
              >
                {t.procurement.saveDraft}
              </Button>
            </div>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.procurement.supplierLabel}
              </label>
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white px-3 text-sm"
              >
                <option value="">—</option>
                {suppliers.map((sup) => (
                  <option key={sup.id} value={sup.id}>
                    {sup.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.procurement.invoiceLabel}
              </label>
              <input
                type="text"
                value={invoiceNumber}
                onChange={(e) => setInvoiceNumber(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-brand-body">
                {t.procurement.noteLabel}
              </label>
              <input
                type="text"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
              />
            </div>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Barcode className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={barcodeInput}
                onChange={(e) => setBarcodeInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    void handleBarcodeLookup();
                  }
                }}
                placeholder={t.procurement.barcodePlaceholder}
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-brand-surface pl-9 pr-3 text-sm"
              />
            </div>
            <Button variant="outline" onClick={() => void handleBarcodeLookup()}>
              {t.procurement.addByBarcode}
            </Button>
            <select
              value={manualProductId}
              onChange={(e) => {
                const pid = Number(e.target.value);
                const found = products.find((p) => p.id === pid);
                if (found) addProductRow(found);
                setManualProductId('');
              }}
              className="min-h-[44px] rounded-xl border border-brand-border bg-white px-3 text-sm"
            >
              <option value="">+ Mahsulot tanlash</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {pick(p.name_uz, p.name_ru)} ({p.barcode || p.sku || p.id})
                </option>
              ))}
            </select>
          </div>

          {draftRows.length > 0 && (
            <div className="overflow-x-auto rounded-xl border border-brand-border">
              <table className="w-full min-w-[600px] text-left text-xs">
                <thead className="bg-slate-50 font-semibold text-slate-500">
                  <tr>
                    <th className="px-3 py-2">{t.procurement.productCol}</th>
                    <th className="px-3 py-2 w-24">{t.procurement.qtyCol}</th>
                    <th className="px-3 py-2 w-32">{t.procurement.costCol}</th>
                    <th className="px-3 py-2 w-36">{t.procurement.expiryCol}</th>
                    <th className="px-3 py-2 w-28">{t.procurement.batchCol}</th>
                    <th className="px-3 py-2 w-10" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border">
                  {draftRows.map((row) => (
                    <tr key={row.key}>
                      <td className="px-3 py-2 font-medium text-brand-ink">
                        {pick(row.product_name_uz || '', row.product_name_ru)}
                        {row.product_barcode && (
                          <div className="font-mono text-[10px] text-slate-400">
                            {row.product_barcode}
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          min={1}
                          value={row.quantity}
                          onChange={(e) =>
                            setDraftRows((prev) =>
                              prev.map((r) =>
                                r.key === row.key
                                  ? { ...r, quantity: Math.max(1, Number(e.target.value)) }
                                  : r,
                              ),
                            )
                          }
                          className="w-20 rounded-lg border border-brand-border px-2 py-1.5 tabular-nums"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          min={0}
                          value={row.cost_price}
                          onChange={(e) =>
                            setDraftRows((prev) =>
                              prev.map((r) =>
                                r.key === row.key
                                  ? { ...r, cost_price: Math.max(0, Number(e.target.value)) }
                                  : r,
                              ),
                            )
                          }
                          className="w-28 rounded-lg border border-brand-border px-2 py-1.5 tabular-nums"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="date"
                          value={row.expiry_date}
                          onChange={(e) =>
                            setDraftRows((prev) =>
                              prev.map((r) =>
                                r.key === row.key ? { ...r, expiry_date: e.target.value } : r,
                              ),
                            )
                          }
                          className="rounded-lg border border-brand-border px-2 py-1.5"
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="text"
                          value={row.batch_code || ''}
                          onChange={(e) =>
                            setDraftRows((prev) =>
                              prev.map((r) =>
                                r.key === row.key ? { ...r, batch_code: e.target.value } : r,
                              ),
                            )
                          }
                          placeholder="LOT-1"
                          className="w-24 rounded-lg border border-brand-border px-2 py-1.5"
                        />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <button
                          type="button"
                          onClick={() =>
                            setDraftRows((prev) => prev.filter((r) => r.key !== row.key))
                          }
                          className="rounded p-1 text-red-500 hover:bg-red-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Modal>

      {/* Create Supplier Modal */}
      <Modal
        open={supplierModalOpen}
        onClose={() => setSupplierModalOpen(false)}
        title={t.procurement.newSupplier}
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setSupplierModalOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button
              disabled={!supName.trim()}
              isLoading={createSupplierMutation.isPending}
              onClick={() => createSupplierMutation.mutate()}
            >
              {t.common.save}
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <input
            type="text"
            placeholder={t.procurement.supplierName}
            value={supName}
            onChange={(e) => setSupName(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <input
            type="tel"
            placeholder={t.procurement.phone}
            value={supPhone}
            onChange={(e) => setSupPhone(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <input
            type="text"
            placeholder={t.procurement.contactPerson}
            value={supContact}
            onChange={(e) => setSupContact(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <input
            type="text"
            placeholder={t.procurement.address}
            value={supAddress}
            onChange={(e) => setSupAddress(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
        </div>
      </Modal>

      {/* Bulk Excel/CSV Import Modal */}
      <Modal
        open={importModalOpen}
        onClose={() => setImportModalOpen(false)}
        title={t.procurement.importTitle}
        size="xl"
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setImportModalOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button
              variant="outline"
              disabled={!importFile}
              isLoading={importDryRunMutation.isPending}
              leftIcon={<Upload className="h-4 w-4" />}
              onClick={() => importFile && importDryRunMutation.mutate(importFile)}
            >
              {t.procurement.dryRunBtn}
            </Button>
            <Button
              disabled={
                !importFile || !importPreview || importPreview.summary.invalid > 0
              }
              isLoading={importCommitMutation.isPending}
              onClick={() => importFile && importCommitMutation.mutate(importFile)}
            >
              {t.procurement.commitBtn}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          <p className="rounded-xl bg-slate-50 p-3 font-mono text-xs text-slate-600">
            {t.procurement.importHint}
          </p>
          <input
            type="file"
            accept=".csv,.xlsx"
            onChange={(e) => {
              setImportFile(e.target.files?.[0] ?? null);
              setImportPreview(null);
            }}
            className="block w-full rounded-xl border border-brand-border p-2.5 text-sm"
          />

          {importPreview && (
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2 tabular-nums">
                <Badge variant="success">
                  {t.procurement.created}: {importPreview.summary.created}
                </Badge>
                <Badge variant="info">
                  {t.procurement.updated}: {importPreview.summary.updated}
                </Badge>
                <Badge variant={importPreview.summary.invalid > 0 ? 'danger' : 'neutral'}>
                  {t.procurement.invalid}: {importPreview.summary.invalid}
                </Badge>
              </div>
              <div className="max-h-72 overflow-auto rounded-xl border border-brand-border">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-50 font-semibold text-slate-500">
                    <tr>
                      <th className="px-3 py-2">{t.procurement.rowCol}</th>
                      <th className="px-3 py-2">{t.procurement.actionCol}</th>
                      <th className="px-3 py-2">Barcode</th>
                      <th className="px-3 py-2">{t.procurement.productCol}</th>
                      <th className="px-3 py-2 text-right">Narx</th>
                      <th className="px-3 py-2">{t.procurement.errorCol}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-brand-border">
                    {importPreview.rows.map((r) => (
                      <tr key={r.row} className={r.action === 'invalid' ? 'bg-red-50/70' : ''}>
                        <td className="px-3 py-2 tabular-nums">{r.row}</td>
                        <td className="px-3 py-2 font-semibold">{r.action}</td>
                        <td className="px-3 py-2 font-mono">{r.barcode || '—'}</td>
                        <td className="px-3 py-2">{r.name_uz || '—'}</td>
                        <td className="px-3 py-2 text-right tabular-nums">
                          {r.price ? formatSom(r.price, locale) : '—'}
                        </td>
                        <td className="px-3 py-2 text-red-700">{r.errors.join('; ') || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
};
