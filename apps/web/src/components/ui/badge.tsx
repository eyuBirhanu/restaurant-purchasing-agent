import { cn } from "@/lib/cn";
import { label } from "@/lib/format";

const tones = {
  neutral: "bg-slate-100 text-slate-700 ring-slate-200",
  info: "bg-brand-50 text-brand-700 ring-brand-100",
  ok: "bg-green-50 text-green-700 ring-green-200",
  warn: "bg-amber-50 text-amber-800 ring-amber-200",
  danger: "bg-red-50 text-red-700 ring-red-200",
};
export type Tone = keyof typeof tones;

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: React.ReactNode }) {
  return (
    <span className={cn("inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", tones[tone])}>
      {children}
    </span>
  );
}

const statusTone: Record<string, Tone> = {
  draft: "neutral", awaiting_approval: "warn", approved: "info", sent: "info", partly_received: "warn",
  received: "ok", closed: "ok", rejected: "neutral", failed: "danger", cancelled: "neutral",
  disputed: "danger", review: "warn", matched: "ok", credited: "ok", open: "warn", explained: "ok",
  confirmed: "ok", ok: "ok", warning: "warn", sending: "warn", blocked: "danger", running: "info",
};

export function StatusBadge({ status }: { status: string }) {
  const text = status === "awaiting_approval" ? "needs approval" : status === "superseded" ? "replaced by newer plan" : label(status);
  return <Badge tone={statusTone[status] ?? "neutral"}>{text}</Badge>;
}
