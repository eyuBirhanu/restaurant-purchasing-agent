"use client";

import { useState } from "react";
import { Check, Clock, Infinity as Always, ListChecks, X } from "lucide-react";
import { etb } from "@/lib/format";
import { useApi } from "@/lib/use-api";
import type { Order } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { ErrorNote } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";

export type DecisionBody = { mode: string; hours?: number; max_amount?: number; expected_version?: number };
type Preview = { also: { number: number; supplier: string; total: number }[]; total: number };

const MODES = [
  { mode: "once", label: "Allow once", hint: "Just this order", icon: Check },
  { mode: "task", label: "Allow for this task", hint: "Held orders from this plan, for limits and price rises", icon: ListChecks },
  { mode: "window", label: "Allow until a time", hint: "This supplier, for a few hours (limits and price rises only)", icon: Clock },
  { mode: "always", label: "Always allow", hint: "A new standing rule for this supplier, up to an amount", icon: Always },
  { mode: "deny", label: "Deny", hint: "Don't send; the reason is recorded", icon: X },
];

/** The five permission modes. The backend enforces them; this only asks. */
export function DecisionPanel({ order, busy, error, onDecide }: {
  order: Order; busy: boolean; error: string | null; onDecide: (body: DecisionBody) => void;
}) {
  const [mode, setMode] = useState("once");
  const [hours, setHours] = useState(8);
  const [amount, setAmount] = useState(Math.ceil(order.total / 1000) * 1000);
  const reasons = order.policy?.reasons ?? [];
  const broad = ["task", "window", "always"].includes(mode);
  const { data: preview } = useApi<Preview>(broad ? `/v1/orders/${order.id}/decision-preview?mode=${mode}${mode === "always" ? `&max_amount=${amount}` : ""}` : null);
  const also = broad ? preview?.also ?? [] : [];
  return (
    <div className="space-y-3">
      {reasons.length > 0 && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <p className="font-medium">Held by your rules:</p>
          <ul className="mt-1 list-disc pl-5">{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      )}
      <fieldset className="grid gap-2 sm:grid-cols-2">
        <legend className="sr-only">Permission</legend>
        {MODES.map(({ mode: m, label, hint, icon: Icon }) => (
          <label key={m} className={cn("flex cursor-pointer items-start gap-2 rounded-md border p-3 text-sm",
            mode === m ? (m === "deny" ? "border-red-300 bg-red-50" : "border-brand-600 bg-brand-50") : "border-slate-200 hover:bg-slate-50")}>
            <input type="radio" name="mode" value={m} checked={mode === m} onChange={() => setMode(m)} className="sr-only" />
            <Icon className="mt-0.5 size-4 shrink-0 text-slate-500" aria-hidden />
            <span><span className="font-medium">{label}</span><span className="block text-xs text-slate-500">{hint}</span></span>
          </label>
        ))}
      </fieldset>
      {mode === "window" && (
        <label className="block text-xs text-slate-600">For how many hours?
          <input type="number" min={1} max={72} value={hours} onChange={(e) => setHours(Number(e.target.value))} className="ml-2 h-8 w-20 rounded-md border border-slate-300 px-2" />
        </label>
      )}
      {mode === "always" && (
        <label className="block text-xs text-slate-600">
          Rule: always allow orders to <strong>{order.supplier.name}</strong> up to ETB
          <input type="number" min={1} value={amount} onChange={(e) => setAmount(Number(e.target.value))} className="ml-2 h-8 w-28 rounded-md border border-slate-300 px-2" />
          <span className="mt-1 block text-slate-500">Standing rules cover spending limits only. A price rise or an unapproved supplier still asks you.</span>
        </label>
      )}
      {mode !== "deny" && !!order.price_changes?.length && (
        <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
          {order.price_changes.map((p) => `Approving makes ETB ${p.new}/${p.unit} the new agreed price for ${p.item} (was ETB ${p.agreed}).`).join(" ")}
        </p>
      )}
      {also.length > 0 && (
        <div className="rounded-md border border-brand-200 bg-brand-50 px-3 py-2 text-sm text-brand-900">
          <p className="font-medium">This permission also sends:</p>
          <ul className="mt-1 list-disc pl-5">{also.map((o) => <li key={o.number}>Order #{o.number} to {o.supplier} ({etb(o.total)})</li>)}</ul>
        </div>
      )}
      <ErrorNote message={error} />
      <Button
        variant={mode === "deny" ? "danger" : "primary"}
        disabled={busy}
        onClick={() => onDecide({ mode, hours: mode === "window" ? hours : undefined, max_amount: mode === "always" ? amount : undefined, expected_version: order.version })}
      >
        {busy ? "Working…" : mode === "deny" ? `Deny order #${order.number}` : also.length ? `Confirm and send ${also.length + 1} orders (${etb(preview?.total ?? order.total)})` : `Confirm and send order #${order.number} (${etb(order.total)})`}
      </Button>
    </div>
  );
}
