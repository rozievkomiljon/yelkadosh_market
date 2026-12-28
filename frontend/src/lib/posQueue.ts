import type { PosTenderMethod } from '../types';
import { api, ApiError } from './api';

export interface PosSalePayload {
  items: Array<{ product_id: number; quantity: number }>;
  payments: Array<{ method: PosTenderMethod; amount: number; tendered_amount?: number }>;
  discount_percent?: number;
  owner_pin?: string;
  override_reason?: string;
  credit_account_id?: number | null;
}

export interface QueuedPosSale {
  /** Idempotency-Key reused on every retry so the backend never double-charges. */
  id: string;
  queuedAt: string;
  total: number;
  payload: PosSalePayload;
  attempts: number;
  lastError?: string;
}

export interface PosSyncResult {
  synced: number;
  remaining: QueuedPosSale[];
  failed: Array<{ id: string; error: string }>;
}

const QUEUE_KEY = 'ym_pos_offline_queue_v1';

export function loadQueue(): QueuedPosSale[] {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(QUEUE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed) ? (parsed as QueuedPosSale[]) : [];
  } catch {
    return [];
  }
}

export function saveQueue(queue: QueuedPosSale[]): void {
  try {
    window.localStorage.setItem(QUEUE_KEY, JSON.stringify(queue));
  } catch {
    // Ignore storage quota errors; the queue is best-effort resilience.
  }
}

export function enqueueSale(sale: QueuedPosSale): QueuedPosSale[] {
  const queue = [...loadQueue(), sale];
  saveQueue(queue);
  return queue;
}

export function removeQueuedSale(id: string): QueuedPosSale[] {
  const queue = loadQueue().filter((sale) => sale.id !== id);
  saveQueue(queue);
  return queue;
}

/** True when the request failed at the network layer (offline), not an HTTP error response. */
export function isNetworkError(err: unknown): boolean {
  return !(err instanceof ApiError);
}

/** Replay queued sales sequentially, reusing each sale's Idempotency-Key. */
export async function syncQueue(): Promise<PosSyncResult> {
  const queue = loadQueue();
  let synced = 0;
  const failed: Array<{ id: string; error: string }> = [];
  const remaining: QueuedPosSale[] = [];

  for (let i = 0; i < queue.length; i++) {
    const sale = queue[i];
    try {
      await api.createPosSale(sale.payload, sale.id);
      synced += 1;
    } catch (err) {
      if (isNetworkError(err)) {
        // Still offline: keep this sale and everything after it queued.
        remaining.push(...queue.slice(i));
        break;
      }
      const message = err instanceof ApiError ? err.message : String(err);
      failed.push({ id: sale.id, error: message });
      remaining.push({ ...sale, attempts: sale.attempts + 1, lastError: message });
    }
  }

  saveQueue(remaining);
  return { synced, remaining, failed };
}
