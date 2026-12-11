import { cn } from "@/lib/cn";
import type { OrderStatus, StockStatus } from "@/lib/types";

const tones = {
  neutral: "bg-slate-100 text-slate-700 ring-slate-200",
  info: "bg-brand-50 text-brand-700 ring-brand-100",
  ok: "bg-green-50 text-green-700 ring-green-200",
  warn: "bg-amber-50 text-amber-800 ring-amber-200",
  danger: "bg-red-50 text-red-700 ring-red-200",
};

export function Badge({ tone = "neutral", children }: { tone?: keyof typeof tones; children: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", tones[tone])}>
      {children}
    </span>
  );
}

const orderTone: Record<OrderStatus, keyof typeof tones> = {
  draft: "neutral", awaiting_approval: "warn", approved: "info", sent: "info", confirmed: "info",
  delivered: "ok", late: "danger", failed: "danger", rejected: "neutral", cancelled: "neutral",
};

export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return <Badge tone={orderTone[status]}>{status.replace("_", " ")}</Badge>;
}

export function StockBadge({ status }: { status: StockStatus }) {
  const map = { ok: ["ok", "In stock"], low: ["warn", "Low"], out: ["danger", "Out"] } as const;
  return <Badge tone={map[status][0]}>{map[status][1]}</Badge>;
}
