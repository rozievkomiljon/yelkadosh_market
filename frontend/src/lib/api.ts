import type {
  AdminAlerts,
  AdminDashboard,
  ApiErrorShape,
  AuditLogEntry,
  AuthResponse,
  Banner,
  BannerPayload,
  Bundle,
  BundlePayload,
  CashbackSummary,
  CashbackTransaction,
  CashShift,
  CatalogImportResult,
  Category,
  CreateOrderPayload,
  CreditAccount,
  CreditTransaction,
  FinancePnlReport,
  GoodsReceipt,
  GoodsReceiptItem,
  Order,
  OrderItem,
  OrderStatus,
  PaymentMethod,
  PickupSlot,
  PosSale,
  PosTenderMethod,
  Product,
  ProductQueryParams,
  ProductRequest,
  ProductRequestCreatePayload,
  ProductRequestCreateResult,
  ProductRequestStatus,
  TopItemsResult,
  PromoValidationRequest,
  PromoValidationResponse,
  ReorderResult,
  Supplier,
  User,
} from '../types';
import { getStoredLocale } from '../i18n';

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');
export const ONLINE_PAYMENTS_ENABLED =
  String(import.meta.env.VITE_ONLINE_PAYMENTS_ENABLED || 'false').toLowerCase() === 'true';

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

function localizedFallback(status: number): string {
  const isRu = getStoredLocale() === 'ru';
  if (status === 403) return isRu ? 'Доступ запрещён (403)' : 'Ruxsat berilmagan (403)';
  if (status === 404) return isRu ? 'Данные не найдены (404)' : "Ma'lumot topilmadi (404)";
  if (status === 409) {
    return isRu
      ? 'Недостаточно остатка или конфликт состояния (409)'
      : 'Zaxira yetarli emas yoki holat mos kelmadi (409)';
  }
  return isRu ? `Ошибка сервера (${status})` : `Server xatoligi (${status})`;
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

function normalizeStatus(raw: unknown): OrderStatus {
  const value = String(raw ?? 'received').toLowerCase();
  if (value === 'pending' || value === 'new' || value === 'reserved') return 'received';
  if (value === 'preparing' || value === 'ready' || value === 'completed' || value === 'cancelled') {
    return value;
  }
  return 'received';
}

function normalizePaymentMethod(raw: unknown): PaymentMethod {
  const value = String(raw ?? 'cash').toLowerCase();
  if (value === 'online' || value === 'card' || value === 'nasiya' || value === 'cash' || value === 'pickup') {
    return value;
  }
  return 'cash';
}

function normalizeUser(raw: Record<string, unknown>): User {
  return {
    id: Number(raw.id ?? 0),
    phone: String(raw.phone ?? ''),
    full_name: String(raw.full_name ?? ''),
    role: (raw.role as User['role']) || 'customer',
    telegram_id: (raw.telegram_id as number | null | undefined) ?? null,
    telegram_username: (raw.telegram_username as string | null | undefined) ?? null,
    loyalty_code: String(raw.loyalty_code ?? raw.qr_code ?? ''),
    loyalty_tier: (raw.loyalty_tier as string | undefined) || '3% VIP',
    cashback_balance: Number(raw.cashback_balance ?? 0),
    preferred_language: ((raw.preferred_language ?? raw.language) as User['preferred_language']) || 'uz',
    is_verified: Boolean(raw.is_verified),
    created_at: raw.created_at as string | undefined,
  };
}

function normalizeCategory(raw: Record<string, unknown>): Category {
  return {
    id: Number(raw.id ?? 0),
    slug: String(raw.slug ?? ''),
    name_uz: String(raw.name_uz ?? ''),
    name_ru: String(raw.name_ru ?? raw.name_uz ?? ''),
    icon: (raw.icon as string | null | undefined) ?? null,
    image: (raw.image as string | null | undefined) ?? null,
    products_count: Number(raw.products_count ?? raw.product_count ?? 0),
    sort_order: typeof raw.sort_order === 'number' ? raw.sort_order : undefined,
  };
}

function normalizeProduct(raw: Record<string, unknown>): Product {
  const stock = Number(raw.stock ?? raw.available_stock ?? 0);
  const oldPrice = raw.original_price ?? raw.old_price;
  const price = Number(raw.price ?? 0);
  return {
    id: Number(raw.id ?? raw.product_id ?? 0),
    slug: String(raw.slug ?? raw.product_slug ?? ''),
    name_uz: String(raw.name_uz ?? raw.product_name_uz ?? ''),
    name_ru: String(raw.name_ru ?? raw.product_name_ru ?? raw.name_uz ?? ''),
    description_uz: String(raw.description_uz ?? raw.desc_uz ?? ''),
    description_ru: String(raw.description_ru ?? raw.desc_ru ?? ''),
    category: (raw.category as Product['category']) ?? null,
    category_slug: raw.category_slug ? String(raw.category_slug) : undefined,
    category_name_uz: raw.category_name_uz ? String(raw.category_name_uz) : undefined,
    category_name_ru: raw.category_name_ru ? String(raw.category_name_ru) : undefined,
    price,
    original_price: typeof oldPrice === 'number' ? oldPrice : null,
    discount_percent: Number(raw.discount_percent ?? 0),
    final_price: typeof raw.final_price === 'number' ? raw.final_price : undefined,
    unit_label: String(raw.unit_label ?? raw.unit ?? ''),
    stock,
    stock_status: (raw.stock_status as Product['stock_status']) ?? undefined,
    image: (raw.image ?? raw.image_url ?? null) as string | null,
    gallery: Array.isArray(raw.gallery)
      ? (raw.gallery as string[])
      : Array.isArray(raw.gallery_urls)
        ? (raw.gallery_urls as string[])
        : [],
    is_flash_sale: Boolean(raw.is_flash_sale),
    is_on_sale: Boolean(raw.is_on_sale ?? (typeof oldPrice === 'number' && oldPrice > price)),
    is_popular: Boolean(raw.is_popular),
    is_favorite: Boolean(raw.is_favorite ?? raw.is_favorited),
    nearest_expiry_date: (raw.nearest_expiry_date as string | null | undefined) ?? null,
    nutrition: (raw.nutrition as Product['nutrition']) ?? null,
    barcode: (raw.barcode as string | null | undefined) ?? null,
    sku: (raw.sku as string | null | undefined) ?? null,
  };
}

function normalizePickupSlot(raw: Record<string, unknown>): PickupSlot {
  return {
    id: Number(raw.id ?? 0),
    code: raw.code ? String(raw.code) : undefined,
    label_uz: String(raw.label_uz ?? ''),
    label_ru: String(raw.label_ru ?? raw.label_uz ?? ''),
    start_time: (raw.start_time as string | null | undefined) ?? null,
    end_time: (raw.end_time as string | null | undefined) ?? null,
    is_express: Boolean(raw.is_express),
    max_orders: typeof raw.max_orders === 'number' ? raw.max_orders : undefined,
    current_orders: typeof raw.current_orders === 'number' ? raw.current_orders : undefined,
    is_available: raw.is_available !== false,
  };
}

function normalizeOrderItem(raw: Record<string, unknown>): OrderItem {
  return {
    id: typeof raw.id === 'number' ? raw.id : undefined,
    product_id: Number(raw.product_id ?? 0),
    product_slug: raw.product_slug ? String(raw.product_slug) : undefined,
    product_name_uz: String(raw.product_name_uz ?? ''),
    product_name_ru: raw.product_name_ru ? String(raw.product_name_ru) : undefined,
    unit_price: Number(raw.unit_price ?? 0),
    quantity: Number(raw.quantity ?? 1),
    line_total: Number(raw.line_total ?? 0),
    image: (raw.image ?? raw.image_url ?? null) as string | null,
    unit_label: raw.unit_label || raw.unit ? String(raw.unit_label ?? raw.unit) : undefined,
  };
}

function normalizeOrder(raw: Record<string, unknown>): Order {
  const slotRaw = raw.pickup_slot;
  const slotObj =
    slotRaw && typeof slotRaw === 'object'
      ? normalizePickupSlot(slotRaw as Record<string, unknown>)
      : null;

  return {
    id: typeof raw.id === 'number' ? raw.id : undefined,
    code: String(raw.code ?? ''),
    tracking_token: raw.tracking_token ? String(raw.tracking_token) : undefined,
    status: normalizeStatus(raw.status),
    payment_method: normalizePaymentMethod(raw.payment_method),
    payment_status: raw.payment_status ? String(raw.payment_status) : undefined,
    customer_name: String(raw.customer_name ?? ''),
    customer_phone: String(raw.customer_phone ?? ''),
    pickup_slot: slotObj,
    pickup_date: (raw.pickup_date as string | null | undefined) ?? null,
    pickup_start_time: (raw.pickup_start_time as string | null | undefined) ?? slotObj?.start_time ?? null,
    pickup_end_time: (raw.pickup_end_time as string | null | undefined) ?? slotObj?.end_time ?? null,
    is_express: Boolean(raw.is_express ?? slotObj?.is_express),
    credit_account: (raw.credit_account as number | null | undefined) ?? null,
    pickup_slot_label_uz: raw.pickup_slot_label_uz ? String(raw.pickup_slot_label_uz) : undefined,
    pickup_slot_label_ru: raw.pickup_slot_label_ru ? String(raw.pickup_slot_label_ru) : undefined,
    items: Array.isArray(raw.items)
      ? raw.items.map((item) => normalizeOrderItem(item as Record<string, unknown>))
      : [],
    subtotal: Number(raw.subtotal ?? 0),
    promo_code: raw.promo_code ? String(raw.promo_code) : null,
    discount_amount: Number(raw.discount_amount ?? raw.promo_discount ?? 0),
    cashback_used: Number(raw.cashback_used ?? 0),
    cashback_earned: typeof raw.cashback_earned === 'number' ? raw.cashback_earned : 0,
    total: Number(raw.total ?? 0),
    note: raw.note ? String(raw.note) : undefined,
    cancel_reason: (raw.cancel_reason as string | null | undefined) ?? null,
    qr_payload: raw.qr_payload ? String(raw.qr_payload) : undefined,
    telegram_deeplink: raw.telegram_deeplink || raw.telegram_deep_link
      ? String(raw.telegram_deeplink ?? raw.telegram_deep_link)
      : undefined,
    telegram_subscribed: Boolean(raw.telegram_subscribed),
    created_at: String(raw.created_at ?? ''),
    updated_at: raw.updated_at ? String(raw.updated_at) : undefined,
  };
}

function normalizeCashback(data: unknown): CashbackSummary {
  if (data && typeof data === 'object' && !Array.isArray(data) && !('results' in data)) {
    const obj = data as Record<string, unknown>;
    const txs = Array.isArray(obj.transactions) ? obj.transactions : [];
    return {
      balance: Number(obj.balance ?? 0),
      rate_percent: typeof obj.rate_percent === 'number' ? obj.rate_percent : 3,
      tier: obj.tier ? String(obj.tier) : '3% VIP',
      loyalty_code: obj.loyalty_code ? String(obj.loyalty_code) : undefined,
      transactions: txs.map((tx) => {
        const row = tx as Record<string, unknown>;
        return {
          id: Number(row.id ?? 0),
          amount: Number(row.amount ?? 0),
          balance_after: typeof row.balance_after === 'number' ? row.balance_after : undefined,
          type: (row.type ?? row.tx_type ?? 'earn') as CashbackTransaction['type'],
          description: String(row.description ?? row.note ?? ''),
          order_code: (row.order_code as string | null | undefined) ?? null,
          created_at: String(row.created_at ?? ''),
        };
      }),
    };
  }
  const rows = unwrapList<Record<string, unknown>>(data);
  const transactions: CashbackTransaction[] = rows.map((row) => ({
    id: Number(row.id ?? 0),
    amount: Number(row.amount ?? 0),
    balance_after: typeof row.balance_after === 'number' ? row.balance_after : undefined,
    type: (row.tx_type ?? row.type ?? 'earn') as CashbackTransaction['type'],
    description: String(row.note ?? row.description ?? ''),
    order_code: (row.order_code as string | null | undefined) ?? null,
    created_at: String(row.created_at ?? ''),
  }));
  const latestBalance = transactions.length > 0 && typeof transactions[0].balance_after === 'number'
    ? transactions[0].balance_after
    : 0;
  return {
    balance: latestBalance,
    rate_percent: 3,
    tier: '3% VIP',
    transactions,
  };
}

function normalizeDashboard(raw: Record<string, unknown>): AdminDashboard {
  const k = (raw.kpis || {}) as Record<string, unknown>;
  const salesRaw = Array.isArray(raw.sales_7d) ? raw.sales_7d : [];
  const topRaw = Array.isArray(raw.top_products) ? raw.top_products : [];
  return {
    kpis: {
      today_revenue: Number(k.today_revenue ?? 0),
      reserved_orders: Number(k.reserved_orders ?? 0),
      low_stock_count: Number(k.low_stock_count ?? 0),
      expiring_soon_count: Number(k.expiring_soon_count ?? 0),
      today_orders_count: Number(k.today_orders_count ?? 0),
      cancelled_today_count: Number(k.cancelled_today_count ?? 0),
      cashback_issued_today: Number(k.cashback_issued_today ?? 0),
    },
    sales_7d: salesRaw.map((row) => {
      const pt = row as Record<string, unknown>;
      return {
        date: String(pt.date ?? ''),
        label: String(pt.label ?? pt.date ?? ''),
        revenue: Number(pt.revenue ?? 0),
        orders_count: Number(pt.orders_count ?? 0),
      };
    }),
    top_products: topRaw.map((row) => {
      const tp = row as Record<string, unknown>;
      return {
        id: Number(tp.id ?? tp.product_id ?? 0),
        name_uz: String(tp.name_uz ?? ''),
        name_ru: tp.name_ru ? String(tp.name_ru) : undefined,
        quantity_sold: Number(tp.quantity_sold ?? tp.qty_sold ?? 0),
        revenue: Number(tp.revenue ?? 0),
      };
    }),
  };
}

function normalizeAlerts(raw: Record<string, unknown>): AdminAlerts {
  const mapItem = (entry: Record<string, unknown>) => ({
    id: Number(entry.product_id ?? entry.id ?? 0),
    batch_id: typeof entry.batch_id === 'number' ? entry.batch_id : undefined,
    slug: entry.slug ? String(entry.slug) : undefined,
    name_uz: String(entry.name_uz ?? ''),
    name_ru: entry.name_ru ? String(entry.name_ru) : undefined,
    unit_label: entry.unit ? String(entry.unit) : undefined,
    stock: Number(entry.quantity ?? entry.available_stock ?? entry.stock ?? 0),
    price: Number(entry.price ?? 0),
    old_price: typeof entry.old_price === 'number' ? entry.old_price : null,
    discount_percent: typeof entry.discount_percent === 'number' ? entry.discount_percent : undefined,
    nearest_expiry_date: (entry.expiry_date ?? entry.nearest_expiry_date ?? null) as string | null,
    days_to_expiry:
      typeof entry.days_left === 'number'
        ? entry.days_left
        : typeof entry.days_to_expiry === 'number'
          ? entry.days_to_expiry
          : null,
    is_flash_sale: Boolean(entry.is_flash_sale),
  });

  return {
    low_stock: Array.isArray(raw.low_stock)
      ? raw.low_stock.map((i) => mapItem(i as Record<string, unknown>))
      : [],
    expiring_soon: Array.isArray(raw.expiring_soon)
      ? raw.expiring_soon.map((i) => mapItem(i as Record<string, unknown>))
      : [],
  };
}

function normalizeAuditLog(raw: Record<string, unknown>): AuditLogEntry {
  return {
    id: Number(raw.id ?? 0),
    actor_name: raw.actor_name ? String(raw.actor_name) : undefined,
    actor_phone: raw.actor_phone ? String(raw.actor_phone) : undefined,
    action: String(raw.action ?? ''),
    target_type: raw.target_type || raw.entity_type ? String(raw.target_type ?? raw.entity_type) : undefined,
    target_id: (raw.target_id ?? raw.entity_id) as string | number | undefined,
    old_value:
      raw.old_value && typeof raw.old_value === 'object'
        ? (raw.old_value as Record<string, unknown>)
        : null,
    new_value:
      raw.new_value && typeof raw.new_value === 'object'
        ? (raw.new_value as Record<string, unknown>)
        : null,
    reason: raw.reason ? String(raw.reason) : undefined,
    created_at: String(raw.created_at ?? ''),
  };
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
    throw new ApiError(
      extractErrorMessage(payload, localizedFallback(res.status)),
      res.status,
      payload && typeof payload === 'object' ? (payload as Record<string, unknown>) : undefined,
    );
  }

  return payload as T;
}

export const api = {
  // Auth
  async login(phone: string, password: string): Promise<AuthResponse> {
    const data = await request<Record<string, unknown>>('/auth/login/', {
      method: 'POST',
      body: { phone, password },
      auth: false,
    });
    return {
      user: normalizeUser((data.user || {}) as Record<string, unknown>),
      access: data.access as string | undefined,
      refresh: data.refresh as string | undefined,
      tokens: data.tokens as AuthResponse['tokens'],
    };
  },
  async register(phone: string, password: string, full_name: string): Promise<AuthResponse> {
    const data = await request<Record<string, unknown>>('/auth/register/', {
      method: 'POST',
      body: { phone, password, full_name },
      auth: false,
    });
    return {
      user: normalizeUser((data.user || {}) as Record<string, unknown>),
      access: data.access as string | undefined,
      refresh: data.refresh as string | undefined,
      tokens: data.tokens as AuthResponse['tokens'],
    };
  },
  requestOtp(phone: string): Promise<{ detail?: string; message?: string; dev_code?: string }> {
    return request('/auth/otp/request/', {
      method: 'POST',
      body: { phone },
      auth: false,
    });
  },
  async verifyOtp(phone: string, code: string, full_name?: string): Promise<AuthResponse> {
    const data = await request<Record<string, unknown>>('/auth/otp/verify/', {
      method: 'POST',
      body: full_name ? { phone, code, full_name } : { phone, code },
      auth: false,
    });
    return {
      user: normalizeUser((data.user || {}) as Record<string, unknown>),
      access: data.access as string | undefined,
      refresh: data.refresh as string | undefined,
      tokens: data.tokens as AuthResponse['tokens'],
    };
  },
  logout(refresh: string): Promise<void> {
    return request<void>('/auth/logout/', {
      method: 'POST',
      body: { refresh },
    });
  },

  // Profile
  async getMe(): Promise<User> {
    const data = await request<Record<string, unknown>>('/me/');
    return normalizeUser(data);
  },
  async updateMe(payload: Partial<Pick<User, 'full_name' | 'preferred_language'>>): Promise<User> {
    const body: Record<string, unknown> = {};
    if (payload.full_name !== undefined) body.full_name = payload.full_name;
    if (payload.preferred_language !== undefined) body.language = payload.preferred_language;
    const data = await request<Record<string, unknown>>('/me/', { method: 'PATCH', body });
    return normalizeUser(data);
  },
  async getCashback(): Promise<CashbackSummary> {
    const data = await request<unknown>('/me/cashback/');
    return normalizeCashback(data);
  },
  async getFavorites(): Promise<Product[]> {
    const data = await request<unknown>('/me/favorites/');
    return unwrapList<Record<string, unknown>>(data).map(normalizeProduct);
  },
  addFavorite(productId: number): Promise<void> {
    return request<void>(`/me/favorites/${productId}/`, { method: 'POST' });
  },
  removeFavorite(productId: number): Promise<void> {
    return request<void>(`/me/favorites/${productId}/`, { method: 'DELETE' });
  },
  async getMyOrders(): Promise<Order[]> {
    const data = await request<unknown>('/me/orders/');
    return unwrapList<Record<string, unknown>>(data).map(normalizeOrder);
  },

  // Catalog
  async getCategories(): Promise<Category[]> {
    const data = await request<unknown>('/categories/', { auth: false });
    return unwrapList<Record<string, unknown>>(data).map(normalizeCategory);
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
    return unwrapList<Record<string, unknown>>(data).map(normalizeProduct);
  },
  async getProduct(slug: string): Promise<Product> {
    const data = await request<Record<string, unknown>>(`/products/${encodeURIComponent(slug)}/`);
    return normalizeProduct(data);
  },
  async getPickupSlots(date?: string): Promise<PickupSlot[]> {
    const qs = date ? `?date=${encodeURIComponent(date)}` : '';
    const data = await request<unknown>(`/pickup-slots/${qs}`, { auth: false });
    return unwrapList<Record<string, unknown>>(data).map(normalizePickupSlot);
  },

  // Promo & Orders
  validatePromo(payload: PromoValidationRequest): Promise<PromoValidationResponse> {
    return request<PromoValidationResponse>('/promos/validate/', {
      method: 'POST',
      body: payload,
    });
  },
  async createOrder(payload: CreateOrderPayload, idempotencyKey: string): Promise<Order> {
    const data = await request<Record<string, unknown>>('/orders/', {
      method: 'POST',
      body: payload,
      headers: {
        'Idempotency-Key': idempotencyKey,
      },
    });
    return normalizeOrder(data);
  },
  async getOrder(code: string, token?: string | null): Promise<Order> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    const qs = token ? `?token=${encodeURIComponent(token)}` : '';
    const data = await request<Record<string, unknown>>(`/orders/${cleanCode}/${qs}`);
    return normalizeOrder(data);
  },
  async reorder(code: string): Promise<ReorderResult> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    const data = await request<Record<string, unknown>>(`/orders/${cleanCode}/reorder/`, {
      method: 'POST',
    });
    const rawItems = Array.isArray(data.items) ? data.items : [];
    const warnings = Array.isArray(data.warnings) ? data.warnings.map(String) : [];
    const items: Array<{ product: Product; quantity: number }> = [];
    for (const entry of rawItems) {
      const row = entry as Record<string, unknown>;
      if (row.product && typeof row.product === 'object') {
        items.push({
          product: normalizeProduct(row.product as Record<string, unknown>),
          quantity: Number(row.quantity ?? 1),
        });
      } else if (row.can_add !== false && Number(row.available_qty ?? 0) > 0) {
        const qty = Math.min(Number(row.requested_qty ?? 1), Number(row.available_qty ?? 1));
        items.push({
          product: normalizeProduct({
            ...row,
            available_stock: row.available_qty,
          }),
          quantity: Math.max(1, qty),
        });
      }
    }
    return { items, warnings };
  },

  // Admin
  async getAdminOrders(
    params: { status?: OrderStatus | ''; pickup_slot?: string; date?: string; payment_method?: string } = {},
  ): Promise<Order[]> {
    const sp = new URLSearchParams();
    if (params.status) sp.set('status', params.status);
    if (params.pickup_slot) sp.set('pickup_slot', params.pickup_slot);
    if (params.date) sp.set('date', params.date);
    if (params.payment_method) sp.set('payment_method', params.payment_method);
    const qs = sp.toString();
    const data = await request<unknown>(`/admin/orders/${qs ? `?${qs}` : ''}`);
    return unwrapList<Record<string, unknown>>(data).map(normalizeOrder);
  },
  async transitionOrder(
    code: string,
    target_status: OrderStatus,
    reason?: string,
    options?: { settlement_method?: 'cash' | 'card' | 'nasiya'; credit_account_id?: number; owner_pin?: string },
  ): Promise<Order> {
    const cleanCode = encodeURIComponent(code.replace(/^#/, ''));
    const body: Record<string, unknown> = { target_status };
    if (reason) body.reason = reason;
    if (options?.settlement_method) body.settlement_method = options.settlement_method;
    if (options?.credit_account_id) body.credit_account_id = options.credit_account_id;
    if (options?.owner_pin) body.owner_pin = options.owner_pin;
    const data = await request<Record<string, unknown>>(`/admin/orders/${cleanCode}/transition/`, {
      method: 'POST',
      body,
    });
    return normalizeOrder(data);
  },
  async getAdminDashboard(): Promise<AdminDashboard> {
    const data = await request<Record<string, unknown>>('/admin/dashboard/');
    return normalizeDashboard(data);
  },
  async getAdminAlerts(): Promise<AdminAlerts> {
    const data = await request<Record<string, unknown>>('/admin/alerts/');
    return normalizeAlerts(data);
  },
  async quickDiscount(productId: number, discount_percent: number, reason: string): Promise<Product> {
    const data = await request<Record<string, unknown>>(`/admin/products/${productId}/quick-discount/`, {
      method: 'POST',
      body: { discount_percent, reason },
    });
    return normalizeProduct(data);
  },
  async getAuditLogs(params: { limit?: number; action?: string } = {}): Promise<AuditLogEntry[]> {
    const sp = new URLSearchParams();
    if (params.limit) sp.set('limit', String(params.limit));
    if (params.action) sp.set('action', params.action);
    const qs = sp.toString();
    const data = await request<unknown>(`/admin/audit-logs/${qs ? `?${qs}` : ''}`);
    return unwrapList<Record<string, unknown>>(data).map(normalizeAuditLog);
  },

  // Procurement (Kirim) & Barcode
  async lookupProductByBarcode(barcode: string): Promise<Product> {
    const clean = encodeURIComponent(barcode.trim());
    const data = await request<Record<string, unknown>>(`/products/barcode/${clean}/`);
    return normalizeProduct(data);
  },
  async getSuppliers(search = ''): Promise<Supplier[]> {
    const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : '';
    const data = await request<unknown>(`/admin/suppliers/${qs}`);
    return unwrapList<Supplier>(data);
  },
  createSupplier(payload: Pick<Supplier, 'name' | 'phone' | 'contact_person' | 'address'>): Promise<Supplier> {
    return request<Supplier>('/admin/suppliers/', { method: 'POST', body: payload });
  },
  async getGoodsReceipts(statusFilter = ''): Promise<GoodsReceipt[]> {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
    const data = await request<unknown>(`/admin/goods-receipts/${qs}`);
    return unwrapList<GoodsReceipt>(data);
  },
  createGoodsReceipt(payload: {
    supplier_id: number;
    invoice_number?: string;
    note?: string;
    items: Array<Pick<GoodsReceiptItem, 'product_id' | 'quantity' | 'cost_price' | 'expiry_date' | 'batch_code'>>;
  }): Promise<GoodsReceipt> {
    return request<GoodsReceipt>('/admin/goods-receipts/', { method: 'POST', body: payload });
  },
  postGoodsReceipt(id: number, reason = ''): Promise<GoodsReceipt> {
    return request<GoodsReceipt>(`/admin/goods-receipts/${id}/post/`, {
      method: 'POST',
      body: { reason },
    });
  },
  importCatalogFile(file: File, mode: 'dry_run' | 'commit', reason = ''): Promise<CatalogImportResult> {
    const form = new FormData();
    form.append('file', file);
    if (reason.trim()) form.append('reason', reason.trim());
    return request<CatalogImportResult>(`/admin/catalog/import/?mode=${mode}`, {
      method: 'POST',
      body: form,
    });
  },

  // POS & Cash Shifts
  getCurrentShift(): Promise<{ shift: CashShift | null }> {
    return request<{ shift: CashShift | null }>('/pos/shifts/current/');
  },
  openShift(opening_cash: number): Promise<CashShift> {
    return request<CashShift>('/pos/shifts/open/', {
      method: 'POST',
      body: { opening_cash },
    });
  },
  closeShift(shiftId: number, actual_cash: number, close_note = ''): Promise<CashShift> {
    return request<CashShift>(`/pos/shifts/${shiftId}/close/`, {
      method: 'POST',
      body: { actual_cash, close_note },
    });
  },
  createPosSale(
    payload: {
      items: Array<{ product_id: number; quantity: number }>;
      payments: Array<{ method: PosTenderMethod; amount: number; tendered_amount?: number }>;
      discount_percent?: number;
      owner_pin?: string;
      override_reason?: string;
      credit_account_id?: number | null;
    },
    idempotencyKey: string,
  ): Promise<PosSale> {
    return request<PosSale>('/pos/sales/', {
      method: 'POST',
      body: payload,
      headers: { 'Idempotency-Key': idempotencyKey },
    });
  },
  refundPosSale(code: string, reason: string, owner_pin = ''): Promise<PosSale> {
    const clean = encodeURIComponent(code.replace(/^#/, ''));
    return request<PosSale>(`/pos/sales/${clean}/refund/`, {
      method: 'POST',
      body: { reason, owner_pin },
    });
  },
  setOwnerPosPin(pin: string): Promise<{ ok: boolean; detail: string }> {
    return request<{ ok: boolean; detail: string }>('/owner/pos-pin/', {
      method: 'POST',
      body: { pin },
    });
  },

  // Nasiya Credit Ledger
  async getNasiyaAccounts(params: { search?: string; filter?: string } = {}): Promise<CreditAccount[]> {
    const sp = new URLSearchParams();
    if (params.search?.trim()) sp.set('search', params.search.trim());
    if (params.filter && params.filter !== 'all') sp.set('filter', params.filter);
    const qs = sp.toString();
    const data = await request<unknown>(`/admin/nasiya/accounts/${qs ? `?${qs}` : ''}`);
    return unwrapList<CreditAccount>(data);
  },
  createNasiyaAccount(payload: {
    customer_name: string;
    phone: string;
    credit_limit: number;
    due_days: number;
    telegram_chat_id?: number | null;
    notes?: string;
  }): Promise<CreditAccount> {
    return request<CreditAccount>('/admin/nasiya/accounts/', { method: 'POST', body: payload });
  },
  async getNasiyaTransactions(accountId: number): Promise<CreditTransaction[]> {
    const data = await request<unknown>(`/admin/nasiya/accounts/${accountId}/transactions/`);
    return unwrapList<CreditTransaction>(data);
  },
  repayNasiya(
    accountId: number,
    payload: { amount: number; payment_method: 'cash' | 'card' | 'transfer'; note?: string },
    idempotencyKey: string,
  ): Promise<{ account: CreditAccount; transaction: CreditTransaction }> {
    return request(`/admin/nasiya/accounts/${accountId}/repay/`, {
      method: 'POST',
      body: payload,
      headers: { 'Idempotency-Key': idempotencyKey },
    });
  },

  // Online Payments (Click / Payme / Sandbox)
  initiateOrderPayment(
    code: string,
    payload: { tracking_token?: string; provider?: 'click' | 'payme' | 'sandbox' } = {},
  ): Promise<{ provider: string; order_code: string; amount: number; checkout_url: string }> {
    const clean = encodeURIComponent(code.replace(/^#/, ''));
    return request(`/payments/orders/${clean}/initiate/`, {
      method: 'POST',
      body: payload,
    });
  },

  // Finance P&L & Export
  getFinancePnl(range: 'today' | '7d' | '30d'): Promise<FinancePnlReport> {
    return request<FinancePnlReport>(`/admin/finance/pnl/?range=${range}`);
  },
  async downloadFinanceExport(range: 'today' | '7d' | '30d', fmt: 'csv' | 'xlsx'): Promise<void> {
    const token = getAccessToken();
    const res = await fetch(`${BASE_URL}/admin/finance/export/?range=${range}&fmt=${fmt}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new ApiError(localizedFallback(res.status), res.status);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `yelkadosh-pnl-${range}.${fmt}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  // Banners (Public + Admin CRUD) & WebP Product Image Upload
  async getBanners(): Promise<Banner[]> {
    const data = await request<unknown>('/banners/', { auth: false });
    return unwrapList<Banner>(data);
  },
  async getAdminBanners(): Promise<Banner[]> {
    const data = await request<unknown>('/admin/banners/');
    return unwrapList<Banner>(data);
  },
  createBanner(payload: BannerPayload): Promise<Banner> {
    const body = buildBannerBody(payload);
    return request<Banner>('/admin/banners/', { method: 'POST', body });
  },
  updateBanner(id: number, payload: Partial<BannerPayload>): Promise<Banner> {
    const body = buildBannerBody(payload);
    return request<Banner>(`/admin/banners/${id}/`, { method: 'PATCH', body });
  },
  deleteBanner(id: number): Promise<void> {
    return request<void>(`/admin/banners/${id}/`, { method: 'DELETE' });
  },
  reorderBanners(orderedIds: number[]): Promise<Banner[]> {
    return request<Banner[]>('/admin/banners/reorder/', {
      method: 'POST',
      body: { ordered_ids: orderedIds },
    });
  },
  async uploadProductImage(productId: number, file: File, reason = ''): Promise<Product> {
    const form = new FormData();
    form.append('image', file);
    if (reason.trim()) form.append('reason', reason.trim());
    const data = await request<Record<string, unknown>>(`/admin/products/${productId}/image/`, {
      method: 'POST',
      body: form,
    });
    return normalizeProduct(data);
  },

  // Bundles (Tayyor to'plamlar) — public + admin CRUD
  async getBundles(): Promise<Bundle[]> {
    const data = await request<unknown>('/bundles/', { auth: false });
    return unwrapList<Bundle>(data);
  },
  async getAdminBundles(): Promise<Bundle[]> {
    const data = await request<unknown>('/admin/bundles/');
    return unwrapList<Bundle>(data);
  },
  createBundle(payload: BundlePayload): Promise<Bundle> {
    return request<Bundle>('/admin/bundles/', { method: 'POST', body: payload });
  },
  updateBundle(id: number, payload: Partial<BundlePayload>): Promise<Bundle> {
    return request<Bundle>(`/admin/bundles/${id}/`, { method: 'PATCH', body: payload });
  },
  deleteBundle(id: number): Promise<void> {
    return request<void>(`/admin/bundles/${id}/`, { method: 'DELETE' });
  },

  // Product requests (Topilmagan tovarni so'rash) — public submit + admin tracking
  createProductRequest(payload: ProductRequestCreatePayload): Promise<ProductRequestCreateResult> {
    return request<ProductRequestCreateResult>('/product-requests/', {
      method: 'POST',
      body: payload,
      auth: false,
    });
  },
  async getAdminProductRequests(status?: ProductRequestStatus | ''): Promise<ProductRequest[]> {
    const qs = status ? `?status=${encodeURIComponent(status)}` : '';
    const data = await request<unknown>(`/admin/product-requests/${qs}`);
    return unwrapList<ProductRequest>(data);
  },
  updateProductRequest(
    id: number,
    payload: { status: ProductRequestStatus; reason?: string },
  ): Promise<ProductRequest> {
    return request<ProductRequest>(`/admin/product-requests/${id}/`, { method: 'PATCH', body: payload });
  },

  // One-tap "Haftalik savatim" — most-ordered in-stock items (falls back to popular essentials)
  async getTopItems(): Promise<TopItemsResult> {
    const data = await request<Record<string, unknown>>('/accounts/top-items/');
    const rawResults = Array.isArray(data.results) ? data.results : [];
    return {
      count: Number(data.count ?? rawResults.length),
      is_fallback: Boolean(data.is_fallback),
      results: rawResults.map((r) => normalizeProduct(r as Record<string, unknown>)),
    };
  },
};

function buildBannerBody(payload: Partial<BannerPayload>): FormData | Record<string, unknown> {
  const hasFiles = Boolean(payload.desktop_image_file || payload.mobile_image_file);
  if (!hasFiles) {
    const clean: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(payload)) {
      if (k === 'desktop_image_file' || k === 'mobile_image_file') continue;
      if (v !== undefined) clean[k] = v;
    }
    return clean;
  }
  const form = new FormData();
  for (const [k, v] of Object.entries(payload)) {
    if (v === undefined) continue;
    if (k === 'desktop_image_file' || k === 'mobile_image_file') {
      if (v instanceof File) form.append(k, v);
      continue;
    }
    if (v === null) {
      form.append(k, '');
    } else if (typeof v === 'boolean') {
      form.append(k, v ? 'true' : 'false');
    } else {
      form.append(k, String(v));
    }
  }
  return form;
}
