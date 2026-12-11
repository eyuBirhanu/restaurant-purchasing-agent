"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, etb, qty } from "@/lib/format";
import type { Order } from "@/lib/types";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { DecisionPanel, type DecisionBody } from "@/components/decision-panel";

export function ApproveView() {
  const { token } = useParams<{ token: string }>();
  const { data, error, loading } = useApi<{ order: Order; used: boolean; expires_at: string }>(`/v1/approval-links/${token}`);
  const act = useAction();
  const [done, setDone] = useState<Order | null>(null);

  async function decide(body: DecisionBody) {
    const r = await act.run(() => api<{ order: Order }>(`/v1/approval-links/${token}/confirm`, { method: "POST", json: body }));
    if (r) setDone(r.order);
  }

  const order = done ?? data?.order;
  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-2xl space-y-4">
        <Link href="/" className="text-xs text-slate-500 hover:text-slate-800">← Open the app</Link>
        {loading && <Card><LoadingRows /></Card>}
        <ErrorNote message={error?.message} />
        {order && (
          <Card>
            <CardHeader title={`Order #${order.number} · ${order.supplier.name}`} description={`${etb(order.total)} · link valid until ${dateTime(data?.expires_at)}`} action={<StatusBadge status={order.status} />} />
            <CardBody className="space-y-4">
              <ul className="divide-y divide-slate-100 text-sm">
                {order.lines?.map((l) => (
                  <li key={l.id} className="flex justify-between py-1.5"><span>{l.item}</span><span className="tabular-nums">{qty(l.quantity, l.unit)} × {etb(l.unit_price)}</span></li>
                ))}
              </ul>
              {done ? (
                <p className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-800">Done. Order #{done.number} is now <strong>{done.status.replace("_", " ")}</strong>.</p>
              ) : data?.used ? (
                <p className="text-sm text-slate-600">This link was already used. <Link className="underline" href={`/orders/${order.id}`}>Open the order</Link>.</p>
              ) : order.status === "awaiting_approval" ? (
                <>
                  <p className="text-xs text-slate-500">Opening this page approved nothing. Choose below to decide.</p>
                  <DecisionPanel order={order} busy={act.busy} error={act.error} onDecide={decide} />
                </>
              ) : (
                <p className="text-sm text-slate-600">This order no longer needs a decision.</p>
              )}
            </CardBody>
          </Card>
        )}
      </div>
    </div>
  );
}
