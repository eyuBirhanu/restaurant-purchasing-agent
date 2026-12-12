import type { Step } from "./types";

/** Agent steps in plain words for people, not developers. */
const VERBS: Record<string, (a: Record<string, unknown>) => string> = {
  get_stock: (a) => (a.item_name ? `Checked ${a.item_name} stock` : "Checked stock levels"),
  explain_order_plan: (a) => `Looked at the ${a.item_name ?? "order"} calculation`,
  list_decisions: () => "Looked at what needs a decision",
  list_orders: () => "Looked at recent orders",
  get_order: (a) => `Opened order #${a.order_number}`,
  get_rules: () => "Read your spending rules",
  get_recipes: (a) => (a.dish_name ? `Read the ${a.dish_name} recipe` : "Read the recipes"),
  get_prices: (a) => `Compared ${a.item_name} prices`,
  recent_activity: () => "Read recent activity",
  get_weekly_report: () => "Read this week's report",
  propose_menu_price: (a) => `Prepared a menu price for ${a.dish_name}`,
  propose_record_delivery: (a) => (a.order_number ? `Prepared the delivery for order #${a.order_number}` : `Prepared a delivery from ${a.supplier_name}`),
  propose_stock_count: (a) => `Prepared a ${a.item_name} count`,
  propose_waste: (a) => `Prepared a ${a.item_name} waste record`,
  record_stock_change: (a) => `Recorded a ${a.item_name} change`,
  propose_order_decision: (a) => `Prepared a decision on order #${a.order_number}`,
  propose_edit_order_line: (a) => `Prepared a change to order #${a.order_number}`,
  propose_extra_order: (a) => `Prepared an order for ${a.item_name}`,
  propose_rule_change: () => "Prepared a rule change",
  propose_supplier_approval: (a) => `Prepared a change for ${a.supplier_name}`,
  propose_supplier_add: (a) => `Prepared adding ${a.name} as a supplier`,
  propose_recipe_change: (a) => `Prepared a ${a.dish_name} recipe change`,
  propose_item_change: (a) => `Prepared a ${a.item_name} settings change`,
  propose_price_change: (a) => `Prepared a ${a.item_name} price change`,
  propose_send_credit_request: () => "Prepared the credit request email",
  propose_shortage_notice: (a) => `Prepared a short-delivery note for order #${a.order_number}`,
  propose_send_reminder: (a) => `Prepared a reminder for order #${a.order_number}`,
  propose_resolve_gap: (a) => `Prepared an explanation for the ${a.item_name} gap`,
  propose_run_planning: () => "Prepared a planning run",
  reply: () => "Wrote the answer",
};

export function stepText(s: Pick<Step, "name" | "args" | "result">): string {
  const verb = VERBS[s.name];
  if (verb) return verb(s.args ?? {});
  return s.result ? String(s.result).slice(0, 120) : s.name.replaceAll("_", " ");
}

/** Same, but in the present tense for live progress ("Checking chicken stock…"). */
export function stepProgress(name: string, args: Record<string, unknown> = {}): string {
  const done = stepText({ name, args, result: undefined });
  return done
    .replace(/^Checked/, "Checking").replace(/^Looked at/, "Looking at").replace(/^Opened/, "Opening")
    .replace(/^Read/, "Reading").replace(/^Compared/, "Comparing").replace(/^Recorded/, "Recording")
    .replace(/^Prepared/, "Preparing").replace(/^Wrote/, "Writing") + "…";
}
