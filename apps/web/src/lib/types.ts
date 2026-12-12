export type Role = "manager" | "staff";
export type User = { id: string; email: string; name: string; role: Role };

export type Check = { code: string; ok: boolean; detail: string };
export type Calculation = {
  text?: string; formula?: string; daily_need?: number; lead_days?: number; review_days?: number;
  need?: number; safety?: number; on_hand?: number; on_order_in_time?: number; on_order_late?: number;
  shortfall?: number; pack_size?: number; order_quantity?: number; trend?: number; item_name?: string;
  days?: { date: string; base: number; holiday: string | null; rain: number | null; forecast: number }[];
};

export type Order = {
  id: string; number: number; status: string; total: number;
  supplier: { id: string; name: string; email: string };
  order_date: string; expected_delivery: string | null; sent_at: string | null; reason: string | null;
  policy: { allowed?: boolean; checks?: Check[]; reasons?: string[]; decision?: string };
  version: number; last_error: string | null; run_key: string | null; created_at: string; line_count: number;
  is_emergency: boolean; supplier_updates: SupplierUpdate[];
  lines?: { id: string; item_id: string; item: string; unit: string; quantity: number; unit_price: number;
    received_quantity: number | null; calculation: Calculation; confirmed_quantity: number | null;
    backorder_date: string | null }[];
  receipt?: { received_by: string; received_on: string; note: string | null } | null;
  invoice_id?: string | null;
  price_changes?: { item: string; unit: string; agreed: number; new: number }[];
  shortage?: { item: string; unit: string; ordered: number; received: number; missing: number; value: number }[];
  shortage_notice?: { id: string; status: string; sent_at: string | null; detail: string | null } | null;
};

export type Finding = {
  item: string; unit: string; ordered: number; received: number; billed: number;
  agreed_price: number; billed_price: number; problems: string[]; amount: number;
};

export type Invoice = {
  id: string; invoice_number: string; status: string; supplier: string | null;
  order: { id: string; number: number } | null; invoice_total: number; disputed_total: number; created_at: string;
  credit: { id: string; status: string; amount: number; subject: string; body: string; sent_at: string | null } | null;
  findings?: Finding[]; review_notes?: string[]; ai?: { model: string; input_tokens: number; output_tokens: number; ms: number };
  lines?: { description: string; quantity: number; unit: string | null; unit_price: number; line_total: number; matched: boolean }[];
};

export type Step = { step: number; name: string; result?: string; tool?: string; model?: string; tokens?: number;
  ms?: number; ok?: boolean; args?: Record<string, unknown> };
export type Run = { id: string; trigger: string; status: string; input: string | null; reply: string | null;
  steps: Step[]; input_tokens: number; output_tokens: number; duration_ms: number; created_at: string; error: string | null };

export type Activity = { id: string; actor: string; action: string; summary: string; status: string;
  run_id: string | null; created_at: string };

export type SupplierUpdate = {
  message: string; summary: string; item: string; unit: string; ordered: number; on_time: number;
  rest_date: string | null; runs_out: string | null; shortage: number;
  dishes: { dish: string; portions: number; sales_at_risk: number }[];
  emergency_order: { id: string; number: number; supplier: string; total: number } | null;
  ai: { model: string; tokens: number }; by: string;
};

export type AgentAction = {
  id: string; kind: string; title: string; details: string[];
  status: "pending" | "done" | "cancelled" | "failed"; result: string | null; link: string | null;
  manager_only: boolean; created_at: string;
};
export type ChatResult = Run & { actions: AgentAction[]; changed: boolean; conversation_id: string; title: string };
export type Conversation = { id: string; title: string; updated_at: string };
