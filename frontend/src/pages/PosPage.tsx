import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Banknote,
  Barcode,
  CreditCard,
  PauseCircle,
  PlayCircle,
  Printer,
  RefreshCw,
  Search,
  ShieldAlert,
  ShoppingBag,
  Trash2,
  Wallet,
  WifiOff,
} from 'lucide-react';
import type { PosSale, PosTenderMethod, Product } from '../types';
import { useAuth } from '../lib/auth';
import { useI18n } from '../i18n';
import { usePageMeta } from '../lib/seo';
import { useToast } from '../lib/toast';
import { api, ApiError } from '../lib/api';
import { formatSom, generateIdempotencyKey } from '../lib/format';
import {
  enqueueSale,
  isNetworkError,
  loadQueue,
  syncQueue,
  type PosSalePayload,
  type QueuedPosSale,
} from '../lib/posQueue';
import { Badge, Button, Modal } from '../components/ui';
import { LanguageSwitcher } from '../components/domain/LanguageSwitcher';
import { ThermalReceipt } from '../components/pos/ThermalReceipt';

interface PosCartLine {
  product: Product;
  quantity: number;
}

interface HeldCart {
  id: string;
  savedAt: string;
  items: PosCartLine[];
  discountPercent: number;
}

type PaymentMode = 'cash' | 'card' | 'split' | 'nasiya';

const HELD_STORAGE_KEY = 'ym_pos_held_carts_v1';

function loadHeldCarts(): HeldCart[] {
  try {
    const raw = window.localStorage.getItem(HELD_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export const PosPage: React.FC = () => {
  const { isAuthenticated, isStaff, isOwner, isLoading: authLoading, openAuthModal } = useAuth();
  const { locale, t, pick } = useI18n();
  usePageMeta(`${t.seo.posTitle} — ${t.brand.name}`);
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const barcodeInputRef = useRef<HTMLInputElement>(null);
  const [scanCode, setScanCode] = useState('');
  const [cart, setCart] = useState<PosCartLine[]>([]);
  const [discountPercent, setDiscountPercent] = useState<number>(0);
  const [heldCarts, setHeldCarts] = useState<HeldCart[]>(() =>
    typeof window !== 'undefined' ? loadHeldCarts() : [],
  );

  // Modals
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [payOpen, setPayOpen] = useState(false);
  const [heldOpen, setHeldOpen] = useState(false);
  const [openShiftModal, setOpenShiftModal] = useState(false);
  const [closeShiftModal, setCloseShiftModal] = useState(false);
  const [receiptSale, setReceiptSale] = useState<PosSale | null>(null);
  const [receiptWidth, setReceiptWidth] = useState<58 | 80>(80);

  // Shift form state
  const [openingCash, setOpeningCash] = useState('0');
  const [actualCash, setActualCash] = useState('0');
  const [closeNote, setCloseNote] = useState('');

  // Payment form state
  const [payMode, setPayMode] = useState<PaymentMode>('cash');
  const [tenderedCash, setTenderedCash] = useState('');
  const [splitCash, setSplitCash] = useState('');
  const [splitCard, setSplitCard] = useState('');
  const [ownerPin, setOwnerPin] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [creditAccountId, setCreditAccountId] = useState<string>('');

  // Offline-resilient POS queue
  const [offlineQueue, setOfflineQueue] = useState<QueuedPosSale[]>(() =>
    typeof window !== 'undefined' ? loadQueue() : [],
  );
  const [isSyncing, setIsSyncing] = useState(false);
  const syncingRef = useRef(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(HELD_STORAGE_KEY, JSON.stringify(heldCarts));
    } catch {
      // Ignore storage quota errors
    }
  }, [heldCarts]);

  const handleSyncQueue = useCallback(async () => {
    if (syncingRef.current) return;
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      showToast(t.pos.offlineStillOffline, 'warning');
      return;
    }
    syncingRef.current = true;
    setIsSyncing(true);
    try {
      const result = await syncQueue();
      setOfflineQueue(result.remaining);
      if (result.synced > 0) {
        void queryClient.invalidateQueries({ queryKey: ['pos-current-shift'] });
        showToast(`${t.pos.offlineSynced}: ${result.synced}`, 'success');
      }
      if (result.failed.length > 0) {
        showToast(result.failed[0].error, 'error');
      }
    } finally {
      syncingRef.current = false;
      setIsSyncing(false);
    }
  }, [queryClient, showToast, t.pos.offlineStillOffline, t.pos.offlineSynced]);

  // Auto-sync when connectivity returns; also attempt once on mount if a queue exists.
  useEffect(() => {
    const onOnline = () => {
      void handleSyncQueue();
    };
    window.addEventListener('online', onOnline);
    if (typeof navigator !== 'undefined' && navigator.onLine && loadQueue().length > 0) {
      void handleSyncQueue();
    }
    return () => window.removeEventListener('online', onOnline);
  }, [handleSyncQueue]);

  const { data: shiftResp, isLoading: shiftLoading } = useQuery({
    queryKey: ['pos-current-shift'],
    queryFn: () => api.getCurrentShift(),
    enabled: isStaff,
    refetchInterval: 30_000,
  });
  const activeShift = shiftResp?.shift ?? null;

  const { data: searchResults = [] } = useQuery({
    queryKey: ['pos-product-search', searchTerm],
    queryFn: () => api.getProducts({ search: searchTerm, in_stock: true }),
    enabled: isStaff && searchOpen,
  });

  const { data: creditAccounts = [] } = useQuery({
    queryKey: ['pos-nasiya-accounts'],
    queryFn: () => api.getNasiyaAccounts(),
    enabled: isStaff && payOpen && payMode === 'nasiya',
  });

  const selectedCreditAccount = creditAccounts.find((a) => String(a.id) === creditAccountId) || null;

  const subtotal = useMemo(
    () => cart.reduce((sum, line) => sum + line.product.price * line.quantity, 0),
    [cart],
  );
  const discountAmount = Math.min(subtotal, Math.round((subtotal * discountPercent) / 100));
  const total = Math.max(0, subtotal - discountAmount);
  const needsOwnerPin =
    !isOwner &&
    (discountPercent > 10 ||
      (payMode === 'nasiya' &&
        selectedCreditAccount !== null &&
        selectedCreditAccount.balance + total > selectedCreditAccount.credit_limit));

  const addProductToCart = useCallback((product: Product) => {
    setCart((prev) => {
      const idx = prev.findIndex((item) => item.product.id === product.id);
      if (idx >= 0) {
        return prev.map((item, i) =>
          i === idx ? { ...item, quantity: item.quantity + 1 } : item,
        );
      }
      return [...prev, { product, quantity: 1 }];
    });
  }, []);

  const handleScanSubmit = async (raw?: string) => {
    const code = (raw ?? scanCode).trim();
    if (!code) return;
    try {
      const product = await api.lookupProductByBarcode(code);
      addProductToCart(product);
      setScanCode('');
      barcodeInputRef.current?.focus();
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : t.procurement.barcodeNotFound, 'error');
      setScanCode('');
      barcodeInputRef.current?.focus();
    }
  };

  const handleHoldCart = useCallback(() => {
    if (cart.length === 0) {
      setHeldOpen(true);
      return;
    }
    const next: HeldCart = {
      id: `HOLD-${Date.now()}`,
      savedAt: new Date().toISOString(),
      items: cart,
      discountPercent,
    };
    setHeldCarts((prev) => [next, ...prev].slice(0, 10));
    setCart([]);
    setDiscountPercent(0);
    showToast(t.pos.holdBtn, 'info');
  }, [cart, discountPercent, showToast, t.pos.holdBtn]);

  // Keyboard shortcuts: F2 search, F4 pay, F9 hold/resume
  useEffect(() => {
    if (!isStaff) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'F2') {
        e.preventDefault();
        setSearchOpen(true);
      } else if (e.key === 'F4') {
        e.preventDefault();
        if (cart.length > 0 && activeShift) {
          setTenderedCash(String(total));
          setSplitCash(String(Math.floor(total / 2)));
          setSplitCard(String(total - Math.floor(total / 2)));
          setPayOpen(true);
        }
      } else if (e.key === 'F9') {
        e.preventDefault();
        handleHoldCart();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeShift, cart.length, handleHoldCart, isStaff, total]);

  const openShiftMutation = useMutation({
    mutationFn: () => api.openShift(Number(openingCash || 0)),
    onSuccess: () => {
      showToast(t.pos.shiftOpen, 'success');
      setOpenShiftModal(false);
      void queryClient.invalidateQueries({ queryKey: ['pos-current-shift'] });
      window.setTimeout(() => barcodeInputRef.current?.focus(), 50);
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const closeShiftMutation = useMutation({
    mutationFn: () =>
      api.closeShift(activeShift!.id, Number(actualCash || 0), closeNote.trim()),
    onSuccess: (closed) => {
      const diffMsg =
        closed.discrepancy === 0
          ? t.pos.shiftClosed
          : `${t.pos.shiftClosed} · ${t.pos.discrepancy}: ${formatSom(closed.discrepancy, locale)}`;
      showToast(diffMsg, closed.discrepancy === 0 ? 'success' : 'warning');
      setCloseShiftModal(false);
      setCloseNote('');
      void queryClient.invalidateQueries({ queryKey: ['pos-current-shift'] });
    },
    onError: (err) => showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error'),
  });

  const buildCheckoutArgs = useCallback((): { payload: PosSalePayload; key: string } => {
    const payments: Array<{ method: PosTenderMethod; amount: number; tendered_amount?: number }> = [];
    if (payMode === 'cash') {
      payments.push({
        method: 'cash',
        amount: total,
        tendered_amount: Math.max(total, Number(tenderedCash || total)),
      });
    } else if (payMode === 'card') {
      payments.push({ method: 'card', amount: total, tendered_amount: total });
    } else if (payMode === 'nasiya') {
      payments.push({ method: 'nasiya', amount: total, tendered_amount: total });
    } else {
      const cashAmt = Math.max(0, Number(splitCash || 0));
      const cardAmt = Math.max(0, Number(splitCard || 0));
      if (cashAmt > 0) payments.push({ method: 'cash', amount: cashAmt, tendered_amount: cashAmt });
      if (cardAmt > 0) payments.push({ method: 'card', amount: cardAmt, tendered_amount: cardAmt });
    }

    return {
      payload: {
        items: cart.map((line) => ({ product_id: line.product.id, quantity: line.quantity })),
        payments,
        discount_percent: discountPercent,
        owner_pin: ownerPin.trim(),
        override_reason: overrideReason.trim(),
        credit_account_id: payMode === 'nasiya' && creditAccountId ? Number(creditAccountId) : null,
      },
      key: generateIdempotencyKey(),
    };
  }, [cart, creditAccountId, discountPercent, ownerPin, overrideReason, payMode, splitCard, splitCash, tenderedCash, total]);

  const resetCheckoutForm = useCallback(() => {
    setPayOpen(false);
    setCart([]);
    setDiscountPercent(0);
    setOwnerPin('');
    setOverrideReason('');
    setCreditAccountId('');
  }, []);

  const checkoutMutation = useMutation({
    mutationFn: ({ payload, key }: { payload: PosSalePayload; key: string }) =>
      api.createPosSale(payload, key),
    onSuccess: (sale) => {
      resetCheckoutForm();
      setReceiptSale(sale);
      void queryClient.invalidateQueries({ queryKey: ['pos-current-shift'] });
      showToast(`${t.pos.receiptTitle}: ${sale.code}`, 'success');
    },
    onError: (err, { payload, key }) => {
      if (isNetworkError(err)) {
        // Connectivity dropped mid-checkout: persist the sale with its Idempotency-Key.
        const queued: QueuedPosSale = {
          id: key,
          queuedAt: new Date().toISOString(),
          total,
          payload,
          attempts: 0,
        };
        setOfflineQueue(enqueueSale(queued));
        resetCheckoutForm();
        showToast(t.pos.offlineQueued, 'warning');
        return;
      }
      showToast(err instanceof ApiError ? err.message : 'Xatolik', 'error');
    },
  });

  if (authLoading || shiftLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-surface text-sm text-brand-body">
        ...
      </div>
    );
  }

  if (!isAuthenticated || !isStaff) {
    return (
      <div className="mx-auto flex min-h-screen max-w-md flex-col items-center justify-center gap-4 px-4 text-center">
        <ShieldAlert className="h-12 w-12 text-brand-amber" />
        <h1 className="font-display text-2xl font-extrabold text-brand-ink">{t.pos.title}</h1>
        <p className="text-sm text-brand-body">
          Faqat kassir yoki do‘kon egasi uchun ruxsat etilgan.
        </p>
        {!isAuthenticated && (
          <Button onClick={openAuthModal}>{t.nav.login}</Button>
        )}
        <Link to="/" className="text-sm font-semibold text-brand-green hover:underline">
          ← {t.nav.home}
        </Link>
      </div>
    );
  }

  const cashTenderedNum = Number(tenderedCash || 0);
  const cashChange = Math.max(0, cashTenderedNum - total);
  const liveCloseDiff = Number(actualCash || 0) - (activeShift?.expected_cash ?? 0);

  return (
    <div className="flex min-h-screen flex-col bg-slate-100 text-brand-ink print:bg-white">
      {/* Top POS bar */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-brand-border bg-brand-ink px-4 py-3 text-white print:hidden">
        <div className="flex items-center gap-3">
          <Link
            to="/admin"
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-white/10 px-3 text-xs font-semibold hover:bg-white/20"
          >
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">{t.pos.backToAdmin}</span>
          </Link>
          <div>
            <h1 className="font-display text-lg font-extrabold leading-none">{t.pos.title}</h1>
            <p className="mt-1 text-[11px] text-slate-300">
              {activeShift
                ? `${t.pos.shiftOpen} #${activeShift.id} · ${t.pos.expectedCash}: ${formatSom(activeShift.expected_cash, locale)}`
                : t.pos.shiftClosed}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {offlineQueue.length > 0 && (
            <div
              className="flex items-center gap-2 rounded-xl border border-amber-400/60 bg-amber-500/20 px-3 py-1.5"
              data-testid="pos-offline-badge"
            >
              <WifiOff className="h-4 w-4 text-amber-300" />
              <span className="text-xs font-bold text-amber-100 tabular-nums">
                {t.pos.offlineQueue} ({offlineQueue.length} {t.pos.offlineQueueCount})
              </span>
              <Button
                variant="outline"
                size="sm"
                className="border-amber-300/60 bg-amber-400/20 text-amber-50 hover:bg-amber-400/30"
                isLoading={isSyncing}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                onClick={() => void handleSyncQueue()}
                data-testid="pos-sync-now"
              >
                {t.pos.offlineSyncNow}
              </Button>
            </div>
          )}
          <LanguageSwitcher />
          {activeShift ? (
            <Button
              variant="outline"
              size="sm"
              className="border-amber-400/50 bg-amber-500/20 text-amber-100 hover:bg-amber-500/30"
              onClick={() => {
                setActualCash(String(activeShift.expected_cash));
                setCloseShiftModal(true);
              }}
            >
              {t.pos.closeShiftBtn}
            </Button>
          ) : (
            <Button size="sm" onClick={() => setOpenShiftModal(true)}>
              {t.pos.openShiftBtn}
            </Button>
          )}
        </div>
      </header>

      {/* Main split workbench */}
      <div className="mx-auto grid w-full max-w-7xl flex-1 gap-4 p-4 lg:grid-cols-[1fr_360px] print:hidden">
        {/* Left: scanner + cart table */}
        <section className="flex flex-col gap-3">
          {!activeShift && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300 bg-brand-amber-soft px-4 py-3 text-sm text-amber-950">
              <span className="font-semibold">{t.pos.shiftClosed} — sotuv qilish uchun smena oching.</span>
              <Button size="sm" onClick={() => setOpenShiftModal(true)}>
                {t.pos.openShiftBtn}
              </Button>
            </div>
          )}

          {/* Barcode input bar */}
          <div className="flex flex-wrap gap-2 rounded-2xl border border-brand-border bg-white p-3 shadow-card">
            <div className="relative flex-1 min-w-[220px]">
              <Barcode className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-brand-green" />
              <input
                ref={barcodeInputRef}
                type="text"
                autoFocus
                data-testid="pos-barcode-input"
                value={scanCode}
                onChange={(e) => setScanCode(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    void handleScanSubmit();
                  }
                }}
                placeholder={t.pos.scanPlaceholder}
                className="min-h-[48px] w-full rounded-xl border border-brand-border bg-brand-surface pl-11 pr-4 text-sm font-medium text-brand-ink focus:border-brand-green focus:bg-white focus:outline-none"
              />
            </div>
            <Button
              variant="outline"
              leftIcon={<Search className="h-4 w-4" />}
              onClick={() => setSearchOpen(true)}
            >
              F2
            </Button>
            <Button
              variant="outline"
              leftIcon={heldCarts.length > 0 ? <PlayCircle className="h-4 w-4" /> : <PauseCircle className="h-4 w-4" />}
              onClick={() => (cart.length > 0 ? handleHoldCart() : setHeldOpen(true))}
            >
              F9{heldCarts.length > 0 ? ` (${heldCarts.length})` : ''}
            </Button>
          </div>

          {/* Cart items table */}
          <div className="flex-1 overflow-auto rounded-2xl border border-brand-border bg-white shadow-card">
            {cart.length === 0 ? (
              <div className="flex h-72 flex-col items-center justify-center gap-2 text-center text-slate-400">
                <ShoppingBag className="h-10 w-10" />
                <p className="text-sm font-medium">{t.pos.emptyCart}</p>
              </div>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-brand-border bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Mahsulot</th>
                    <th className="px-4 py-3 text-right">Narx</th>
                    <th className="px-4 py-3 text-center">Miqdor</th>
                    <th className="px-4 py-3 text-right">Summa</th>
                    <th className="px-4 py-3 w-12" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-brand-border">
                  {cart.map((line) => (
                    <tr key={line.product.id}>
                      <td className="px-4 py-3">
                        <p className="font-semibold text-brand-ink">
                          {pick(line.product.name_uz, line.product.name_ru)}
                        </p>
                        <p className="font-mono text-[11px] text-slate-400">
                          {line.product.barcode || line.product.sku || `#${line.product.id}`}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums">
                        {formatSom(line.product.price, locale)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="mx-auto inline-flex items-center gap-2 rounded-xl border border-brand-border p-1">
                          <button
                            type="button"
                            className="h-8 w-8 rounded-lg bg-slate-100 font-bold hover:bg-slate-200"
                            onClick={() =>
                              setCart((prev) =>
                                prev
                                  .map((item) =>
                                    item.product.id === line.product.id
                                      ? { ...item, quantity: item.quantity - 1 }
                                      : item,
                                  )
                                  .filter((item) => item.quantity > 0),
                              )
                            }
                          >
                            −
                          </button>
                          <span className="min-w-[28px] text-center font-bold tabular-nums">
                            {line.quantity}
                          </span>
                          <button
                            type="button"
                            className="h-8 w-8 rounded-lg bg-slate-100 font-bold hover:bg-slate-200"
                            onClick={() => addProductToCart(line.product)}
                          >
                            +
                          </button>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right font-bold tabular-nums">
                        {formatSom(line.product.price * line.quantity, locale)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={() =>
                            setCart((prev) => prev.filter((item) => item.product.id !== line.product.id))
                          }
                          className="rounded-lg p-1.5 text-red-500 hover:bg-red-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </section>

        {/* Right: Totals & Checkout */}
        <aside className="flex flex-col gap-3 rounded-2xl border border-brand-border bg-white p-4 shadow-card">
          <div className="space-y-2 border-b border-brand-border pb-4 text-sm tabular-nums">
            <div className="flex justify-between text-brand-body">
              <span>{t.pos.subtotal}</span>
              <span className="font-semibold text-brand-ink">{formatSom(subtotal, locale)}</span>
            </div>
            <div>
              <label className="mb-1 flex items-center justify-between text-xs font-semibold text-brand-body">
                <span>{t.pos.discountPercent}</span>
                {needsOwnerPin && (
                  <Badge variant="warning">PIN</Badge>
                )}
              </label>
              <input
                type="number"
                min={0}
                max={90}
                value={discountPercent}
                onChange={(e) => setDiscountPercent(Math.min(90, Math.max(0, Number(e.target.value || 0))))}
                className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm font-bold tabular-nums"
              />
              {!isOwner && (
                <p className="mt-1 text-[11px] text-slate-400">{t.pos.discountCapNote}</p>
              )}
            </div>
            {discountAmount > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>{t.pos.discountAmount}</span>
                <span className="font-bold">-{formatSom(discountAmount, locale)}</span>
              </div>
            )}
          </div>

          <div className="py-2 tabular-nums">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              {t.pos.total}
            </p>
            <p className="mt-1 font-display text-3xl font-extrabold text-brand-ink">
              {formatSom(total, locale)}
            </p>
          </div>

          <Button
            size="lg"
            className="w-full min-h-[54px] text-base font-extrabold"
            disabled={!activeShift || cart.length === 0}
            onClick={() => {
              setTenderedCash(String(total));
              setSplitCash(String(Math.floor(total / 2)));
              setSplitCard(String(total - Math.floor(total / 2)));
              setPayOpen(true);
            }}
          >
            {t.pos.payBtn}
          </Button>

          {heldCarts.length > 0 && (
            <Button variant="outline" size="sm" onClick={() => setHeldOpen(true)}>
              {t.pos.heldCarts} ({heldCarts.length})
            </Button>
          )}
        </aside>
      </div>

      {/* Product Search Modal (F2) */}
      <Modal
        open={searchOpen}
        onClose={() => setSearchOpen(false)}
        title={t.pos.searchTitle}
        size="lg"
      >
        <div className="space-y-3">
          <input
            type="search"
            autoFocus
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={t.procurement.barcodePlaceholder}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
          <div className="max-h-80 divide-y divide-brand-border overflow-auto rounded-xl border border-brand-border">
            {searchResults.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  addProductToCart(p);
                  setSearchOpen(false);
                }}
                className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-brand-green-soft/50"
              >
                <div>
                  <p className="font-semibold text-brand-ink">{pick(p.name_uz, p.name_ru)}</p>
                  <p className="text-xs text-slate-400">
                    {p.barcode || p.sku || '—'} · Qoldiq: {p.stock}
                  </p>
                </div>
                <span className="font-bold tabular-nums text-brand-ink">
                  {formatSom(p.price, locale)}
                </span>
              </button>
            ))}
          </div>
        </div>
      </Modal>

      {/* Payment Modal (F4) */}
      <Modal
        open={payOpen}
        onClose={() => setPayOpen(false)}
        title={t.pos.payTitle}
        size="md"
        footer={
          <div className="flex w-full justify-end gap-2">
            <Button variant="outline" onClick={() => setPayOpen(false)}>
              {t.common.cancel}
            </Button>
            <Button
              isLoading={checkoutMutation.isPending}
              disabled={
                (payMode === 'cash' && cashTenderedNum < total) ||
                (payMode === 'split' && Number(splitCash || 0) + Number(splitCard || 0) !== total) ||
                (payMode === 'nasiya' && !creditAccountId) ||
                (needsOwnerPin && (!ownerPin.trim() || !overrideReason.trim()))
              }
              onClick={() => checkoutMutation.mutate(buildCheckoutArgs())}
            >
              {t.pos.completeSale}
            </Button>
          </div>
        }
      >
        <div className="space-y-4">
          <div className="rounded-xl bg-slate-50 p-3 text-center tabular-nums">
            <p className="text-xs text-slate-500">{t.pos.total}</p>
            <p className="font-display text-2xl font-extrabold text-brand-ink">
              {formatSom(total, locale)}
            </p>
          </div>

          <div className="grid grid-cols-4 gap-2">
            {(
              [
                ['cash', t.pos.cash, Banknote],
                ['card', t.pos.card, CreditCard],
                ['split', t.pos.split, Wallet],
                ['nasiya', t.pos.nasiya, ShieldAlert],
              ] as const
            ).map(([mode, label, Icon]) => (
              <button
                key={mode}
                type="button"
                onClick={() => setPayMode(mode)}
                className={`flex min-h-[52px] flex-col items-center justify-center gap-1 rounded-xl border text-xs font-bold transition-colors ${
                  payMode === mode
                    ? 'border-brand-green bg-brand-green-soft text-emerald-900'
                    : 'border-brand-border text-brand-body hover:bg-slate-50'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </button>
            ))}
          </div>

          {payMode === 'cash' && (
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-brand-body">
                {t.pos.tendered}
              </label>
              <input
                type="number"
                value={tenderedCash}
                onChange={(e) => setTenderedCash(e.target.value)}
                className="min-h-[48px] w-full rounded-xl border border-brand-border px-3 text-base font-bold tabular-nums"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setTenderedCash(String(total))}
                  className="rounded-lg border border-brand-border px-3 py-1.5 text-xs font-semibold hover:bg-slate-100"
                >
                  {t.pos.exact}
                </button>
                {[10000, 50000, 100000].map((add) => (
                  <button
                    key={add}
                    type="button"
                    onClick={() => setTenderedCash(String(Math.max(total, Number(tenderedCash || 0)) + add))}
                    className="rounded-lg border border-brand-border px-3 py-1.5 text-xs font-semibold tabular-nums hover:bg-slate-100"
                  >
                    +{formatSom(add, locale)}
                  </button>
                ))}
              </div>
              <div className="flex justify-between rounded-xl bg-emerald-50 px-3 py-2 text-sm font-bold text-emerald-900 tabular-nums">
                <span>{t.pos.change}:</span>
                <span data-testid="pos-change">{formatSom(cashChange, locale)}</span>
              </div>
            </div>
          )}

          {payMode === 'split' && (
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-semibold">{t.pos.cash}</label>
                <input
                  type="number"
                  value={splitCash}
                  onChange={(e) => {
                    const val = Math.max(0, Math.min(total, Number(e.target.value || 0)));
                    setSplitCash(String(val));
                    setSplitCard(String(total - val));
                  }}
                  className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm font-bold tabular-nums"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">{t.pos.card}</label>
                <input
                  type="number"
                  value={splitCard}
                  onChange={(e) => {
                    const val = Math.max(0, Math.min(total, Number(e.target.value || 0)));
                    setSplitCard(String(val));
                    setSplitCash(String(total - val));
                  }}
                  className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm font-bold tabular-nums"
                />
              </div>
            </div>
          )}

          {payMode === 'nasiya' && (
            <div className="space-y-2">
              <label className="mb-1 block text-xs font-semibold">{t.pos.selectCreditAccount}</label>
              <select
                value={creditAccountId}
                onChange={(e) => setCreditAccountId(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white px-3 text-sm"
              >
                <option value="">—</option>
                {creditAccounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.customer_name} ({acc.phone}) — Qarz: {formatSom(acc.balance, locale)} / Limit:{' '}
                    {formatSom(acc.credit_limit, locale)}
                  </option>
                ))}
              </select>
              {selectedCreditAccount && (
                <p
                  className={`text-xs font-semibold tabular-nums ${
                    selectedCreditAccount.balance + total > selectedCreditAccount.credit_limit
                      ? 'text-red-700'
                      : 'text-emerald-700'
                  }`}
                >
                  Yangi qarz: {formatSom(selectedCreditAccount.balance + total, locale)} / Limit:{' '}
                  {formatSom(selectedCreditAccount.credit_limit, locale)}
                </p>
              )}
            </div>
          )}

          {needsOwnerPin && (
            <div className="space-y-2 rounded-xl border border-amber-300 bg-brand-amber-soft p-3">
              <p className="text-xs font-bold text-amber-900">{t.pos.ownerPinTitle}</p>
              <input
                type="password"
                placeholder={t.pos.ownerPinLabel}
                value={ownerPin}
                onChange={(e) => setOwnerPin(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-amber-300 bg-white px-3 text-sm"
              />
              <input
                type="text"
                placeholder={t.pos.overrideReason}
                value={overrideReason}
                onChange={(e) => setOverrideReason(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-amber-300 bg-white px-3 text-sm"
              />
            </div>
          )}
        </div>
      </Modal>

      {/* Held Carts Modal (F9) */}
      <Modal
        open={heldOpen}
        onClose={() => setHeldOpen(false)}
        title={t.pos.heldCarts}
      >
        <div className="space-y-2">
          {heldCarts.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">—</p>
          ) : (
            heldCarts.map((hc) => (
              <div
                key={hc.id}
                className="flex items-center justify-between rounded-xl border border-brand-border p-3"
              >
                <div>
                  <p className="font-mono text-xs font-bold">{hc.id}</p>
                  <p className="text-xs text-slate-500">
                    {hc.items.length} ta · {hc.discountPercent}%
                  </p>
                </div>
                <Button
                  size="sm"
                  onClick={() => {
                    setCart(hc.items);
                    setDiscountPercent(hc.discountPercent);
                    setHeldCarts((prev) => prev.filter((item) => item.id !== hc.id));
                    setHeldOpen(false);
                  }}
                >
                  {t.pos.resumeBtn}
                </Button>
              </div>
            ))
          )}
        </div>
      </Modal>

      {/* Open Shift Modal */}
      <Modal
        open={openShiftModal}
        onClose={() => setOpenShiftModal(false)}
        title={t.pos.openShiftBtn}
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setOpenShiftModal(false)}>
              {t.common.cancel}
            </Button>
            <Button
              isLoading={openShiftMutation.isPending}
              onClick={() => openShiftMutation.mutate()}
            >
              {t.pos.openShiftBtn}
            </Button>
          </div>
        }
      >
        <label className="mb-1 block text-xs font-semibold text-brand-body">
          {t.pos.openingCash}
        </label>
        <input
          type="number"
          min={0}
          value={openingCash}
          onChange={(e) => setOpeningCash(e.target.value)}
          className="min-h-[48px] w-full rounded-xl border border-brand-border px-3 text-base font-bold tabular-nums"
        />
      </Modal>

      {/* Close Shift Modal */}
      <Modal
        open={closeShiftModal}
        onClose={() => setCloseShiftModal(false)}
        title={t.pos.closeShiftBtn}
        footer={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setCloseShiftModal(false)}>
              {t.common.cancel}
            </Button>
            <Button
              variant="danger"
              isLoading={closeShiftMutation.isPending}
              onClick={() => closeShiftMutation.mutate()}
            >
              {t.pos.closeShiftBtn}
            </Button>
          </div>
        }
      >
        <div className="space-y-3 tabular-nums">
          <div className="flex justify-between rounded-xl bg-slate-50 px-3 py-2 text-sm">
            <span>{t.pos.expectedCash}:</span>
            <span className="font-bold">{formatSom(activeShift?.expected_cash ?? 0, locale)}</span>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-brand-body">
              {t.pos.actualCash}
            </label>
            <input
              type="number"
              min={0}
              value={actualCash}
              onChange={(e) => setActualCash(e.target.value)}
              className="min-h-[48px] w-full rounded-xl border border-brand-border px-3 text-base font-bold"
            />
          </div>
          <div
            className={`flex justify-between rounded-xl px-3 py-2 text-sm font-bold ${
              liveCloseDiff === 0 ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-700'
            }`}
          >
            <span>{t.pos.discrepancy}:</span>
            <span>{formatSom(liveCloseDiff, locale)}</span>
          </div>
          <input
            type="text"
            placeholder={t.pos.closeNote}
            value={closeNote}
            onChange={(e) => setCloseNote(e.target.value)}
            className="min-h-[44px] w-full rounded-xl border border-brand-border px-3 text-sm"
          />
        </div>
      </Modal>

      {/* Thermal Receipt Modal + Print View */}
      {receiptSale && (
        <Modal
          open={Boolean(receiptSale)}
          onClose={() => setReceiptSale(null)}
          title={t.pos.receiptTitle}
          footer={
            <div className="flex w-full items-center justify-between gap-2 print:hidden">
              <div className="inline-flex rounded-lg border border-brand-border p-0.5 text-xs font-bold">
                <button
                  type="button"
                  onClick={() => setReceiptWidth(58)}
                  className={`rounded-md px-2.5 py-1 ${receiptWidth === 58 ? 'bg-brand-ink text-white' : ''}`}
                >
                  58mm
                </button>
                <button
                  type="button"
                  onClick={() => setReceiptWidth(80)}
                  className={`rounded-md px-2.5 py-1 ${receiptWidth === 80 ? 'bg-brand-ink text-white' : ''}`}
                >
                  80mm
                </button>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  leftIcon={<Printer className="h-4 w-4" />}
                  onClick={() => window.print()}
                >
                  {t.pos.printReceipt}
                </Button>
                <Button onClick={() => setReceiptSale(null)}>
                  {t.pos.newSale}
                </Button>
              </div>
            </div>
          }
        >
          <ThermalReceipt sale={receiptSale} widthMm={receiptWidth} />
        </Modal>
      )}

      {/* Dedicated print-only thermal receipt container */}
      {receiptSale && (
        <div className="hidden print:block">
          <ThermalReceipt sale={receiptSale} widthMm={receiptWidth} />
        </div>
      )}
    </div>
  );
};
