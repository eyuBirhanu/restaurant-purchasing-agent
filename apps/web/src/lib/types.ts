// Mirrors the backend schemas (apps/api/app/schemas).

export type StockStatus = "ok" | "low" | "out";

export type OrderStatus =
  | "draft" | "awaiting_approval" | "approved" | "sent" | "confirmed"
  | "delivered" | "late" | "failed" | "rejected" | "cancelled";

export type GrantMode = "once" | "task" | "window" | "always" | "deny";

export interface Item {
  id: string; name: string; category: string; unit: string;
  on_hand: number; par_level: number; reorder_point: number; status: StockStatus;
  preferred_supplier: string | null; earliest_expiry: string | null;
}

export interface OrderLine { item: string; unit: string; quantity: number; unit_price: number; calculation: string | null }

export interface Order {
  id: string; number: number; supplier: string; status: OrderStatus; total: number;
  reason: string | null; expected_delivery: string | null; created_at: string; lines: OrderLine[];
}

export interface ActivityEntry {
  id: string; created_at: string; actor: "agent" | "manager" | "system";
  action: string; summary: string; status: "ok" | "blocked" | "failed";
}

export interface ApiError { error: { code: string; message: string; request_id?: string } }
