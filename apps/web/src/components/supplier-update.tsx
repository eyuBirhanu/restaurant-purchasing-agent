"use client";

import Link from "next/link";
import { useState } from "react";
import { AlertTriangle, MessageSquareWarning } from "lucide-react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/use-api";
import { day, etb, qty } from "@/lib/format";
import type { Order, SupplierUpdate } from "@/lib/types";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ErrorNote, Spinner } from "@/components/ui/feedback";

function exampleMessage(order: Order) {
  const line = order.lines?.[0];
  if (!line) return "";
  const now = Math.max(1, Math.round(line.quantity / 3));
  const rest = new Date(order.expected_delivery ?? Date.now());
  rest.setDate(rest.getDate() + 6);
  const when = rest.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  return `Hello, sorry for the trouble. We can only deliver ${now} ${line.unit} of ${line.item.toLowerCase()} on the planned day. The remaining ${line.quantity - now} ${line.unit} will come on ${when}. Everything else is fine.`;
}

export function SupplierUpdateImpact({ u }: { u: SupplierUpdate }) {
  const risk = u.dishes.reduce((s, d) => s + d.sales_at_risk, 0);
  return (
    <div className={`rounded-md border p-3 text-sm ${u.runs_out ? "border-red-200 bg-red-50/60" : "border-green-200 bg-green-50"}`}>
      <p className="text-xs italic text-slate-500">&ldquo;{u.message}&rdquo;</p>
      <p className="mt-2"><strong>{u.item}:</strong> only {qty(u.on_time, u.unit)} of {qty(u.ordered, u.unit)} on time{u.rest_date ? `; the rest on ${day(u.rest_date)}` : ""}.</p>
      {u.runs_out ? (
        <>
          <p className="mt-1 flex items-center gap-1.5 font-medium text-red-800"><AlertTriangle className="size-4" /> Runs out {day(u.runs_out)} · {qty(u.shortage, u.unit)} short · about {etb(risk)} of sales at risk</p>
          <ul className="mt-1 list-disc pl-5 text-xs text-slate-700">
            {u.dishes.map((d) => <li key={d.dish}>{d.dish}: about {d.portions} portions ({etb(d.sales_at_risk)})</li>)}
          </ul>
          {u.emergency_order ? (
            <p className="mt-2">Emergency order <Link className="font-medium text-brand-700 underline" href={`/orders/${u.emergency_order.id}`}>#{u.emergency_order.number} to {u.emergency_order.supplier} ({etb(u.emergency_order.total)})</Link> is waiting for your approval.</p>
          ) : <p className="mt-2 text-slate-600">No approved backup supplier can deliver in time.</p>}
        </>
      ) : <p className="mt-1 text-green-800">Stock still covers demand until the rest arrives. No action needed.</p>}
      <p className="mt-2 text-[11px] text-slate-400">Read by {u.ai.model} · {u.ai.tokens} tokens · impact calculated in code</p>
    </div>
  );
}

export function SupplierUpdateCard({ order, onDone }: { order: Order; onDone: (o: Order) => void }) {
  const [message, setMessage] = useState(() => exampleMessage(order));
  const act = useAction();
  async function submit() {
    const r = await act.run(() => api<{ order: Order }>(`/v1/orders/${order.id}/supplier-update`, { method: "POST", json: { message } }));
    if (r) onDone(r.order);
  }
  return (
    <Card>
      <CardHeader title="Supplier reply" description="Demo: simulate the supplier's email reply. Reading a real inbox needs a restricted Gmail permission, so it's a later step." />
      <CardBody className="space-y-3">
        <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={3} maxLength={2000}
          className="w-full rounded-md border border-slate-300 p-2 text-sm" aria-label="Supplier message" />
        <ErrorNote message={act.error} />
        <Button variant="secondary" onClick={submit} disabled={act.busy || message.trim().length < 5}>
          {act.busy ? <Spinner /> : <MessageSquareWarning className="size-4" />} Simulate supplier reply
        </Button>
      </CardBody>
    </Card>
  );
}
