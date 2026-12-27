import type {
  AdminAlerts,
  AdminDashboard,
  ApiErrorShape,
  AuditLogEntry,
  AuthResponse,
  CashbackSummary,
  Category,
  CreateOrderPayload,
  Order,
  OrderStatus,
  PickupSlot,
  Product,
  ProductQueryParams,
  PromoValidationRequest,
  PromoValidationResponse,
  User,
} from '../types';
import { getStoredLocale } from '../i18n';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');

const ACCESS_TOKEN_KEY = 'ym_access_token';
const REFRESH_TOKEN_KEY = 'ym_refresh_token';

export class ApiError extends Error implements ApiErrorShape {
  status: number;
  details?: Record<string, unknown>;

  constructor(message: string, status: number, details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

export function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(REFRESH_TOKEN_KEY);
}

export function setTokens(access: string, refresh?: string): void {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(ACCESS_TOKEN_KEY, access);
  if (refresh) {
    window.localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
  }
}

export function clearTokens(): void {
  if (typeof window === 'undefined') return;
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
}

let refreshPromise: Promise<string | null> | null = null;

async function tryRefreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${BASE_URL}/auth/token/refresh/`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept-Language': getStoredLocale(),
          },
          body: JSON.stringify({ refresh }),
        });
        if (!res.ok) {
          clearTokens();
          return null;
        }
        const data = (await res.json()) as { access?: string; refresh?: string };
        if (!data.access) {
          clearTokens();
          return null;
        }
        setTokens(data.access, data.refresh);
        return data.access;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }

  return refreshPromise;
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload) return fallback;
  if (typeof payload === 'string') return payload;
  if (typeof payload === 'object') {
    const obj = payload as Record<string, unknown>;
    if (typeof obj.detail === 'string') return obj.detail;
    if (typeof obj.message === 'string') return obj.message;
    if (typeof obj.error === 'string') return obj.error;
    for (const val of Object.values(obj)) {
      if (Array.isArray(val) && typeof val[0] === 'string') return val[0];
      if (typeof val === 'string') return val;
    }
  }
  return fallback;
}

function unwrapList<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === 'object' && Array.isArray((data as { results?: unknown }).results)) {
    return (data as { results: T[] }).results;
  }
  return [];
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
  body?: unknown;
  headers?: Record<string, string>;
  auth?: boolean;
  _retried?: boolean;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, headers = {}, auth = true, _retried = false } = options;

  const finalHeaders: Record<string, string> = {
    'Accept-Language': getStoredLocale(),
    ...headers,
  };

  if (body !== undefined && !(body instanceof FormData)) {
    finalHeaders['Content-Type'] = 'application/json';
  }

  if (auth) {
    const token = getAccessToken();
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`;
    }
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    method,
    headers: finalHeaders,
    body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
  });

  if (res.status === 401 && auth && !_retried && getRefreshToken()) {
    const nextToken = await tryRefreshAccessToken();
    if (nextToken) {
      return request<T>(path, { ...options, _retried: true });
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const contentType = res.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const payload: unknown = isJson ? await res.json().catch(() => null) : await res.text().catch(() => '');

  if (!res.ok) {
    const fallback = res.status === 403
      ? 'Ruxsat berilmagan (403)'
      : res.status === 404
        ? 'Ma’lumot topilmadi (404)'
        : `Server xatoligi (${res.status})`;
    throw new ApiError(
      extractErrorMessage(payload, fallback),
      res.status,
      payload && typeof payload === 'object' ? (payload as Record<string, unknown>) : undefined,
    );
  }

  return payload as T;
}

export const api = {
  // Auth
  login(phone: string, password: string): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/login/', {
      method: 'POST',
      body: { phone, password },
      auth: false,
    });
  },
  register(phone: string, password: string, full_name: string): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/register/', {
      method: 'POST',
      body: { phone, password, full_name },
      auth: false,
    });
  },
  requestOtp(phone: string): Promise<{ message?: string; dev_code?: string }> {
    return request('/auth/otp/request/', {
      method: 'POST',
      body: { phone },
      auth: false,
    });
  },
  verifyOtp(phone: string, code: string, full_name?: string): Promise<AuthResponse> {
    return request<AuthResponse>('/auth/otp/verify/', {
      method: 'POST',
      body: full_name ? { phone, code, full_name } : { phone, code },
      auth: false,
    });
  },
  logout(refresh: string): Promise<void> {
    return request<void>('/auth/logout/', {
      method: 'POST',
      body: { refresh },
    });
  },

  // Profile
  getMe(): Promise<User> {
    return request<User>('/me/');
  },
  updateMe(payload: Partial<Pick<User, 'full_name' | 'preferred_language'>>): Promise<User> {
    return request<User>('/me/', { method: 'PATCH', body: payload });
  },
  getCashback(): Promise<CashbackSummary> {
    return request<CashbackSummary>('/me/cashback/');
  },
  async getFavorites(): Promise<Product[]> {
    const data = await request<unknown>('/me/favorites/');
    return unwrapList<Product>(data);
  },
  addFavorite(productId: number): Promise<void> {
    return request<void>(`/me/favorites/${productId}/`, { method: 'POST' });
  },
  removeFavorite(productId: number): Promise<void> {
    return request<void>(`/me/favorites/${productId}/`, { method: 'DELETE' });
  },
  async getMyOrders(): Promise<Order[]> {
    const data = await request<unknown>('/me/orders/');
    return unwrapList<Order>(data);
  },

  // Catalog
  async getCategories(): Promise<Category[]> {
    const data = await request<unknown>('/categories/', { auth: false });
    return unwrapList<Category>(data);
  },
  async getProducts(params: ProductQueryParams = {}): Promise<Product[]> {
    const sp = new URLSearchParams();
    if (params.search?.trim()) sp.set('search', params.search.trim());
    if (params.category) sp.set('category', params.category);
    if (params.in_stock) sp.set('in_stock', 'true');
    if (params.on_sale) sp.set('on_sale', 'true');
    if (params.is_flash_sale) sp.set('is_flash_sale', 'true');
    if (params.sort) sp.set('sort', params.sort);
    const qs = sp.toString();
    const data = await request<unknown>(`/products/${qs ? `?${qs}` : ''}`);
    return unwrapList<Product>(data);
  },
  getProduct(slug: string): Promise<Product> {
    return request<Product>(`/products/${encodeURIComponent(slug)}/`);
  },
  async getPickupSlots(): Promise<PickupSlot[]> {
    const data = await request<unknown>('/pickup-slots/', { auth: false });
    return unwrapList<PickupSlot>(data);
  },

  // Promo & Orders
  validatePromo(payload: PromoValidationRequest): Promise<PromoValidationResponse> {
    return request<PromoValidationResponse>('/promos/validate/', {
      method: 'POST',
      body: payload,
    });
  },
  createOrder(payload: CreateOrderPayload, idempotencyKey: string): Promise<Order> {
    return request<Order>('/orders/', {
      method: 'POST',
      body: payload,
      headers: {
        'Idempotency-Key': idempotencyKey,
      },
    });
  },
  getOrder(code: string, token?: string | null): Promise<Order> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    const qs = token ? `?token=${encodeURIComponent(token)}` : '';
    return request<Order>(`/orders/${cleanCode}/${qs}`);
  },
  reorder(code: string): Promise<{ items?: Array<{ product: Product; quantity: number }>; order?: Order }> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    return request(`/orders/${cleanCode}/reorder/`, { method: 'POST' });
  },

  // Admin
  async getAdminOrders(params: { status?: OrderStatus | ''; pickup_slot?: string } = {}): Promise<Order[]> {
    const sp = new URLSearchParams();
    if (params.status) sp.set('status', params.status);
    if (params.pickup_slot) sp.set('pickup_slot', params.pickup_slot);
    const qs = sp.toString();
    const data = await request<unknown>(`/admin/orders/${qs ? `?${qs}` : ''}`);
    return unwrapList<Order>(data);
  },
  transitionOrder(code: string, target_status: OrderStatus, reason?: string): Promise<Order> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    return request<Order>(`/admin/orders/${cleanCode}/transition/`, {
      method: 'POST',
      body: reason ? { target_status, reason } : { target_status },
    });
  },
  getAdminDashboard(): Promise<AdminDashboard> {
    return request<AdminDashboard>('/admin/dashboard/');
  },
  getAdminAlerts(): Promise<AdminAlerts> {
    return request<AdminAlerts>('/admin/alerts/');
  },
  quickDiscount(productId: number, discount_percent: number, reason: string): Promise<Product> {
    return request<Product>(`/admin/products/${productId}/quick-discount/`, {
      method: 'POST',
      body: { discount_percent, reason },
    });
  },
  async getAuditLogs(): Promise<AuditLogEntry[]> {
    const data = await request<unknown>('/admin/audit-logs/');
    return unwrapList<AuditLogEntry>(data);
  },
};
