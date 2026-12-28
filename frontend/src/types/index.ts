export type Locale = 'uz' | 'ru';

export type UserRole = 'customer' | 'staff' | 'owner';

export type OrderStatus = 'received' | 'preparing' | 'ready' | 'completed' | 'cancelled';

export type PaymentMethod = 'cash' | 'card' | 'nasiya' | 'pickup' | 'online';

export type SortOption = 'popular' | 'price_asc' | 'price_desc' | 'discount' | 'newest';

export interface Banner {
  id: number;
  title_uz: string;
  title_ru: string;
  subtitle_uz: string;
  subtitle_ru: string;
  cta_text_uz: string;
  cta_text_ru: string;
  cta_url: string;
  desktop_image: string;
  mobile_image: string;
  bg_color: string;
  sort_order: number;
  starts_at: string | null;
  ends_at: string | null;
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface BannerPayload {
  title_uz: string;
  title_ru: string;
  subtitle_uz?: string;
  subtitle_ru?: string;
  cta_text_uz?: string;
  cta_text_ru?: string;
  cta_url?: string;
  desktop_image?: string;
  mobile_image?: string;
  desktop_image_file?: File | null;
  mobile_image_file?: File | null;
  bg_color?: string;
  sort_order?: number;
  starts_at?: string | null;
  ends_at?: string | null;
  is_active?: boolean;
  reason?: string;
}

export interface BundleItem {
  product_id: number;
  slug: string;
  name_uz: string;
  name_ru: string;
  unit: string;
  price: number;
  image: string | null;
  quantity: number;
  available_stock: number;
  line_total: number;
}

export interface Bundle {
  id: number;
  title_uz: string;
  title_ru: string;
  desc_uz: string;
  desc_ru: string;
  image: string | null;
  bundle_price: number;
  sort_order: number;
  is_active: boolean;
  items: BundleItem[];
  original_total: number;
  savings_amount: number;
  is_available: boolean;
}

export interface BundlePayload {
  title_uz: string;
  title_ru: string;
  desc_uz?: string;
  desc_ru?: string;
  image?: string;
  bundle_price: number;
  is_active?: boolean;
  sort_order?: number;
  items: Array<{ product_id: number; quantity: number }>;
  reason?: string;
}

export type ProductRequestStatus = 'new' | 'ordered' | 'stocked';

export interface ProductRequest {
  id: number;
  query_text: string;
  customer_phone: string;
  customer_name: string;
  status: ProductRequestStatus;
  count: number;
  created_at: string;
  updated_at?: string;
}

export interface ProductRequestCreatePayload {
  query_text: string;
  customer_phone?: string;
  customer_name?: string;
}

export interface ProductRequestCreateResult {
  id: number;
  query_text: string;
  count: number;
  status: ProductRequestStatus;
  created: boolean;
  detail: string;
}

export interface TopItemsResult {
  count: number;
  is_fallback: boolean;
  results: Product[];
}

export interface User {
  id: number;
  phone: string;
  full_name: string;
  role: UserRole;
  telegram_id?: number | null;
  telegram_username?: string | null;
  loyalty_code?: string;
  loyalty_tier?: string;
  cashback_balance: number;
  preferred_language?: Locale;
  is_verified?: boolean;
  created_at?: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface AuthResponse {
  user: User;
  tokens?: AuthTokens;
  access?: string;
  refresh?: string;
}

export interface Category {
  id: number;
  slug: string;
  name_uz: string;
  name_ru: string;
  icon?: string | null;
  image?: string | null;
  products_count?: number;
  sort_order?: number;
}

export interface ProductNutrition {
  calories?: number | string | null;
  protein?: number | string | null;
  fat?: number | string | null;
  carbs?: number | string | null;
}

export interface Product {
  id: number;
  slug: string;
  name_uz: string;
  name_ru: string;
  description_uz?: string;
  description_ru?: string;
  category?: Category | number | null;
  category_slug?: string;
  category_name_uz?: string;
  category_name_ru?: string;
  price: number;
  original_price?: number | null;
  discount_percent?: number;
  final_price?: number;
  unit_label?: string;
  stock: number;
  stock_status?: 'in_stock' | 'low_stock' | 'out_of_stock';
  image?: string | null;
  gallery?: string[];
  is_flash_sale?: boolean;
  is_on_sale?: boolean;
  is_popular?: boolean;
  is_favorite?: boolean;
  nearest_expiry_date?: string | null;
  nutrition?: ProductNutrition | null;
  calories?: number | string | null;
  protein?: number | string | null;
  fat?: number | string | null;
  carbs?: number | string | null;
  sku?: string | null;
  barcode?: string | null;
}

export interface ProductQueryParams {
  search?: string;
  category?: string;
  in_stock?: boolean;
  on_sale?: boolean;
  is_flash_sale?: boolean;
  sort?: SortOption;
}

export interface PickupSlot {
  id: number;
  code?: string;
  label_uz: string;
  label_ru: string;
  start_time?: string | null;
  end_time?: string | null;
  is_express?: boolean;
  max_orders?: number;
  current_orders?: number;
  is_available?: boolean;
}

export interface PromoValidationRequest {
  code: string;
  subtotal: number;
}

export interface PromoValidationResponse {
  valid: boolean;
  code: string;
  discount_amount: number;
  discount_percent?: number;
  min_order_amount?: number;
  message?: string;
}

export interface OrderItemInput {
  product_id: number;
  quantity: number;
}

export interface CreateOrderPayload {
  items: OrderItemInput[];
  pickup_slot_id: number;
  pickup_date?: string;
  customer_name: string;
  customer_phone: string;
  payment_method: PaymentMethod;
  promo_code?: string;
  use_cashback?: boolean;
  note?: string;
}

export interface OrderItem {
  id?: number;
  product_id: number;
  product_slug?: string;
  product_name_uz: string;
  product_name_ru?: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  image?: string | null;
  unit_label?: string;
}

export interface Order {
  id?: number;
  code: string;
  tracking_token?: string;
  status: OrderStatus;
  payment_method: PaymentMethod;
  payment_status?: string;
  customer_name: string;
  customer_phone: string;
  pickup_slot?: PickupSlot | null;
  pickup_date?: string | null;
  pickup_start_time?: string | null;
  pickup_end_time?: string | null;
  is_express?: boolean;
  credit_account?: number | null;
  pickup_slot_label_uz?: string;
  pickup_slot_label_ru?: string;
  items: OrderItem[];
  subtotal: number;
  promo_code?: string | null;
  discount_amount: number;
  cashback_used: number;
  cashback_earned?: number;
  total: number;
  note?: string;
  cancel_reason?: string | null;
  qr_payload?: string;
  telegram_deeplink?: string;
  telegram_subscribed?: boolean;
  created_at: string;
  updated_at?: string;
}

export interface ReorderResult {
  items: Array<{ product: Product; quantity: number }>;
  warnings: string[];
}

export interface CashbackTransaction {
  id: number;
  amount: number;
  balance_after?: number;
  type: 'earn' | 'spend' | 'refund' | 'adjustment';
  description?: string;
  order_code?: string | null;
  created_at: string;
}

export interface CashbackSummary {
  balance: number;
  rate_percent?: number;
  tier?: string;
  loyalty_code?: string;
  transactions: CashbackTransaction[];
}

export interface DashboardKpis {
  today_revenue: number;
  reserved_orders: number;
  low_stock_count: number;
  expiring_soon_count: number;
  today_orders_count: number;
  cancelled_today_count: number;
  cashback_issued_today: number;
}

export interface SalesPoint {
  date: string;
  label: string;
  revenue: number;
  orders_count: number;
}

export interface TopProduct {
  id: number;
  name_uz: string;
  name_ru?: string;
  quantity_sold: number;
  revenue: number;
}

export interface AdminDashboard {
  kpis: DashboardKpis;
  sales_7d: SalesPoint[];
  top_products: TopProduct[];
}

export interface AlertItem {
  id: number;
  batch_id?: number;
  slug?: string;
  name_uz: string;
  name_ru?: string;
  unit_label?: string;
  stock: number;
  price: number;
  old_price?: number | null;
  discount_percent?: number;
  nearest_expiry_date?: string | null;
  days_to_expiry?: number | null;
  is_flash_sale?: boolean;
}

export interface AdminAlerts {
  low_stock: AlertItem[];
  expiring_soon: AlertItem[];
}

export interface AuditLogEntry {
  id: number;
  actor_name?: string;
  actor_phone?: string;
  action: string;
  target_type?: string;
  target_id?: string | number;
  old_value?: Record<string, unknown> | null;
  new_value?: Record<string, unknown> | null;
  reason?: string;
  created_at: string;
}

export interface CartItem {
  product: Product;
  quantity: number;
}

export interface AppliedPromo {
  code: string;
  discountAmount: number;
  discountPercent?: number;
  message?: string;
}

export interface ApiErrorShape {
  message: string;
  status: number;
  details?: Record<string, unknown>;
}

// --- Phase 1: Procurement (Kirim) & Bulk Import ---
export interface Supplier {
  id: number;
  name: string;
  phone: string;
  contact_person: string;
  address: string;
  tax_id?: string;
  notes?: string;
  is_active: boolean;
  created_at?: string;
}

export interface GoodsReceiptItem {
  id?: number;
  product_id: number;
  product_name_uz?: string;
  product_name_ru?: string;
  product_barcode?: string | null;
  product_unit?: string;
  quantity: number;
  cost_price: number;
  expiry_date: string;
  batch_code?: string;
  stock_batch?: number | null;
  line_total?: number;
}

export interface GoodsReceipt {
  id: number;
  code: string;
  supplier: number;
  supplier_name: string;
  status: 'draft' | 'posted';
  invoice_number: string;
  total_cost: number;
  note: string;
  created_by_name?: string;
  posted_by_name?: string;
  posted_at?: string | null;
  created_at: string;
  items: GoodsReceiptItem[];
}

export interface CatalogImportRow {
  row: number;
  action: 'create' | 'update' | 'invalid';
  barcode?: string | null;
  sku?: string | null;
  name_uz: string;
  price?: number | null;
  cost_price?: number | null;
  quantity?: number | null;
  expiry_date?: string | null;
  errors: string[];
}

export interface CatalogImportResult {
  mode: 'dry_run' | 'commit';
  committed: boolean;
  summary: {
    total: number;
    created: number;
    updated: number;
    invalid: number;
    batches_created?: number;
  };
  rows: CatalogImportRow[];
}

// --- Phase 2: POS (Kassa) & Shifts ---
export interface CashShift {
  id: number;
  cashier: number;
  cashier_name: string;
  status: 'open' | 'closed';
  opening_cash: number;
  expected_cash: number;
  actual_cash: number | null;
  discrepancy: number;
  cash_sales_total: number;
  card_sales_total: number;
  nasiya_sales_total: number;
  cash_repayments_total: number;
  refunds_total: number;
  cash_refunds_total: number;
  sales_count: number;
  opened_at: string;
  closed_at: string | null;
  closed_by_name?: string;
  close_note?: string;
}

export type PosTenderMethod = 'cash' | 'card' | 'nasiya';

export interface PosPayment {
  id?: number;
  method: PosTenderMethod;
  amount: number;
  tendered_amount: number;
  change_amount: number;
  created_at?: string;
}

export interface PosSaleItem {
  id?: number;
  product?: number | null;
  product_name_uz: string;
  product_name_ru?: string;
  barcode?: string;
  unit?: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface PosSale {
  id: number;
  code: string;
  shift: number;
  cashier: number;
  cashier_name: string;
  status: 'completed' | 'refunded';
  payment_method: 'cash' | 'card' | 'nasiya' | 'split';
  subtotal: number;
  discount_percent: string | number;
  discount_amount: number;
  override_by_name?: string;
  override_reason?: string;
  total: number;
  tendered_total: number;
  change_amount: number;
  refund_reason?: string;
  refunded_by_name?: string;
  refunded_at?: string | null;
  created_at: string;
  items: PosSaleItem[];
  payments: PosPayment[];
}

// --- Phase 3: Nasiya Credit Ledger ---
export interface CreditAccount {
  id: number;
  customer_name: string;
  phone: string;
  telegram_chat_id?: number | null;
  credit_limit: number;
  balance: number;
  available_credit: number;
  due_days: number;
  next_due_date: string | null;
  status_flag: 'clear' | 'ok' | 'due_soon' | 'overdue';
  is_active: boolean;
  notes?: string;
  created_at?: string;
}

export interface CreditTransaction {
  id: number;
  account: number;
  tx_type: 'debt_add' | 'repayment' | 'adjustment';
  amount: number;
  balance_after: number;
  payment_method: string;
  pos_sale_code?: string | null;
  note: string;
  created_by_name?: string;
  override_by_name?: string;
  created_at: string;
}

// --- Phase 5: Finance P&L & Dead Stock ---
export interface FinancePnlSummary {
  total_revenue: number;
  pos_revenue: number;
  click_collect_revenue: number;
  pos_orders_count: number;
  click_collect_orders_count: number;
  cogs: number;
  gross_profit: number;
  margin_percent: number;
  refunds_count: number;
  refunds_total: number;
  nasiya_issued: number;
  nasiya_collected: number;
  total_active_debt: number;
  overdue_debt: number;
  shift_discrepancy_net: number;
  shift_discrepancy_count: number;
  dead_stock_count: number;
  dead_stock_frozen_value: number;
}

export interface FinanceDailyPoint {
  date: string;
  label: string;
  pos_revenue: number;
  online_revenue: number;
  revenue: number;
  cogs: number;
  gross_profit: number;
  orders_count: number;
}

export interface DeadStockItem {
  product_id: number;
  slug: string;
  barcode?: string | null;
  name_uz: string;
  name_ru: string;
  category_name_uz: string;
  unit: string;
  price: number;
  cost_price: number;
  available_stock: number;
  frozen_value: number;
  days_without_sale: number;
}

export interface FinancePnlReport {
  range: string;
  start_date: string;
  end_date: string;
  summary: FinancePnlSummary;
  daily: FinanceDailyPoint[];
  top_products: Array<{
    product_id: number | null;
    name_uz: string;
    name_ru: string;
    qty_sold: number;
    revenue: number;
  }>;
  dead_stock: DeadStockItem[];
}
