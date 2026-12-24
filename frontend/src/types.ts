export type Role = "viewer" | "operator" | "admin";

export interface User {
  id: number;
  username: string;
  role: Role;
}

export interface Listing {
  marketplace: string;
  external_sku: string;
  external_product_id: string | null;
}

export interface Product {
  id: number;
  sku: string;
  name: string;
  listings: Listing[];
}

export interface Metric {
  product_id?: number;
  product_name?: string;
  marketplace?: string;
  qty_sold?: number;
  revenue: string;
  cogs: string;
  expenses: string;
  profit: string;
  margin: number;
}

export interface InventoryItem {
  product_id: number;
  product_name: string;
  qty: number;
  value: string;
  average_purchase_price: string;
}

export interface ExpenseItem {
  product_id: number;
  product_name: string;
  marketplace: string;
  commission: string;
  logistics: string;
  advertising: string;
  total: string;
}

export interface Summary {
  period: { from: string; to: string };
  totals: Metric;
  by_product: Metric[];
  by_marketplace: Metric[];
  by_product_marketplace: Metric[];
  expenses: {
    commission: string;
    logistics: string;
    advertising: string;
    total: string;
    items: ExpenseItem[];
  };
  inventory: { total_value: string; items: InventoryItem[] };
}

export interface Purchase {
  id: number;
  product_id: number;
  product_name: string;
  date: string;
  qty: number;
  unit_price: string;
  total: string;
}

export interface Allocation {
  purchase_id: number;
  purchase_date: string | null;
  qty: number;
  cost_per_unit: string;
  cost: string;
}

export interface Sale {
  id: number;
  product_id: number;
  product_name?: string;
  marketplace: string;
  date: string;
  qty: number;
  unit_price: string;
  revenue: string;
  status: string;
  cogs: string;
  expenses: string;
  profit: string;
  margin: number;
  source: string | null;
  external_id: string | null;
  allocations: Allocation[];
  expense_record: {
    commission: string;
    logistics: string;
    advertising: string;
    total: string;
  } | null;
}

export interface ProductDetails {
  product: Product;
  kpi: Metric;
  by_marketplace: Metric[];
  sales: Sale[];
  purchases: Array<{ id: number; date: string; qty: number; unit_price: string; total: string }>;
  inventory_batches: Array<{
    purchase_id: number;
    purchase_date: string;
    unit_price: string;
    remaining_qty: number;
    remaining_value: string;
  }>;
}

export interface SyncStatus {
  last_runs: Array<{
    id: number;
    source: string;
    dataset: string;
    started_at: string;
    finished_at: string | null;
    status: string;
    rows_received: number;
    rows_upserted: number;
    rows_unrecognized: number;
    rows_discrepancies: number;
    error_message: string | null;
  }>;
  watermarks: Array<{
    source: string;
    dataset: string;
    last_success_at: string;
    overlap_days: number;
  }>;
  unrecognized_skus: Array<{
    source: string;
    external_sku: string;
    first_seen_at: string;
    last_seen_at: string;
    raw_payload: string;
  }>;
  discrepancies: Array<{
    id: number;
    sale_id: number | null;
    source: string;
    external_id: string | null;
    field: string;
    expected_value: string;
    actual_value: string;
    severity: string;
    resolved: boolean;
    created_at: string;
  }>;
}
