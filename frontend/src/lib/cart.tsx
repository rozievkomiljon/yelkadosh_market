import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { AppliedPromo, CartItem, Product } from '../types';
import { calcCartTotals, type CartTotals } from './format';

const CART_STORAGE_KEY = 'ym_cart_items';
const PROMO_STORAGE_KEY = 'ym_cart_promo';

interface CartContextValue {
  items: CartItem[];
  isOpen: boolean;
  promo: AppliedPromo | null;
  openCart: () => void;
  closeCart: () => void;
  addItem: (product: Product, qty?: number) => void;
  setQuantity: (productId: number, qty: number) => void;
  removeItem: (productId: number) => void;
  getQuantity: (productId: number) => number;
  clearCart: () => void;
  setPromo: (promo: AppliedPromo | null) => void;
  loadReorderItems: (reordered: Array<{ product: Product; quantity: number }>) => void;
  getTotals: (useCashback?: boolean, cashbackBalance?: number) => CartTotals;
  itemsCount: number;
}

const CartContext = createContext<CartContextValue | null>(null);

function loadStoredItems(): CartItem[] {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(CART_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed) ? (parsed as CartItem[]) : [];
  } catch {
    return [];
  }
}

function loadStoredPromo(): AppliedPromo | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(PROMO_STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as AppliedPromo;
  } catch {
    return null;
  }
}

export const CartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [items, setItems] = useState<CartItem[]>(() => loadStoredItems());
  const [promo, setPromoState] = useState<AppliedPromo | null>(() => loadStoredPromo());
  const [isOpen, setIsOpen] = useState<boolean>(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(items));
    } catch {
      // Ignore storage quota issues
    }
  }, [items]);

  useEffect(() => {
    try {
      if (promo) {
        window.localStorage.setItem(PROMO_STORAGE_KEY, JSON.stringify(promo));
      } else {
        window.localStorage.removeItem(PROMO_STORAGE_KEY);
      }
    } catch {
      // Ignore storage quota issues
    }
  }, [promo]);

  const openCart = useCallback(() => setIsOpen(true), []);
  const closeCart = useCallback(() => setIsOpen(false), []);

  const addItem = useCallback((product: Product, qty = 1) => {
    if (product.stock <= 0) return;
    setItems((prev) => {
      const existing = prev.find((item) => item.product.id === product.id);
      if (existing) {
        const nextQty = Math.min(product.stock, existing.quantity + qty);
        return prev.map((item) =>
          item.product.id === product.id ? { product, quantity: nextQty } : item,
        );
      }
      return [...prev, { product, quantity: Math.min(product.stock, Math.max(1, qty)) }];
    });
  }, []);

  const setQuantity = useCallback((productId: number, qty: number) => {
    setItems((prev) => {
      if (qty <= 0) {
        return prev.filter((item) => item.product.id !== productId);
      }
      return prev.map((item) => {
        if (item.product.id !== productId) return item;
        const capped = item.product.stock > 0 ? Math.min(item.product.stock, qty) : qty;
        return { ...item, quantity: capped };
      });
    });
  }, []);

  const removeItem = useCallback((productId: number) => {
    setItems((prev) => prev.filter((item) => item.product.id !== productId));
  }, []);

  const getQuantity = useCallback(
    (productId: number): number => {
      return items.find((item) => item.product.id === productId)?.quantity ?? 0;
    },
    [items],
  );

  const clearCart = useCallback(() => {
    setItems([]);
    setPromoState(null);
  }, []);

  const setPromo = useCallback((next: AppliedPromo | null) => {
    setPromoState(next);
  }, []);

  const loadReorderItems = useCallback(
    (reordered: Array<{ product: Product; quantity: number }>) => {
      const next = reordered
        .filter((entry) => entry.product && entry.quantity > 0)
        .map((entry) => ({
          product: entry.product,
          quantity:
            entry.product.stock > 0 ? Math.min(entry.product.stock, entry.quantity) : entry.quantity,
        }))
        .filter((entry) => entry.quantity > 0);
      setItems(next);
      setIsOpen(true);
    },
    [],
  );

  const getTotals = useCallback(
    (useCashback = false, cashbackBalance = 0): CartTotals => {
      return calcCartTotals(items, promo, useCashback, cashbackBalance);
    },
    [items, promo],
  );

  const itemsCount = useMemo(
    () => items.reduce((sum, item) => sum + item.quantity, 0),
    [items],
  );

  const value = useMemo<CartContextValue>(
    () => ({
      items,
      isOpen,
      promo,
      openCart,
      closeCart,
      addItem,
      setQuantity,
      removeItem,
      getQuantity,
      clearCart,
      setPromo,
      loadReorderItems,
      getTotals,
      itemsCount,
    }),
    [
      items,
      isOpen,
      promo,
      openCart,
      closeCart,
      addItem,
      setQuantity,
      removeItem,
      getQuantity,
      clearCart,
      setPromo,
      loadReorderItems,
      getTotals,
      itemsCount,
    ],
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
};

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) {
    throw new Error('useCart must be used within CartProvider');
  }
  return ctx;
}
