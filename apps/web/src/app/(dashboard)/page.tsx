"use client";

import Link from "next/link";
import { AlertTriangle, BadgeCheck, Boxes, CircleDollarSign, FileWarning, Mail, Play, ShoppingCart, Truck } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, day, etb, qty } from "@/lib/format";
import type { Order, Run } from "@/lib/types";
import { useMe } from "@/components/auth";
import { GettingStarted } from "@/components/getting-started";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Stat } from "@/components/ui/stat";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";

type Decision = { kind: "order" | "invoice" | "gap" | "reminder" | "shortage"; id: string; title: string; amount: number | null; detail: string };
type Dashboard = {
  date: string; restaurant: string;
  money: { disputed_open: number; recovered: number; stock_gaps: number };
  counts: { orders_sent_today: number; decisions: number; low_stock: number; deliveries_due: number };
  decisions: Decision[]; deliveries_due: Order[];
  low_stock: { id: string; name: string; on_hand: number; unit: string; safety_stock: number }[];
  runs: Run[]; google: { connected: boolean; email: string | null; last_error: string | null };
};

const HREF: Record<Decision["kind"], (id: string) => string> = {
  order: (id) => `/orders/${id}`, invoice: (id) => `/invoices/${id}`, gap: () => "/stock", reminder: () => "/activity#emails", shortage: (id) => `/orders/${id}`,
};
const KIND: Record<Decision["kind"], string> = { order: "Order", invoice: "Invoice", gap: "Stock gap", reminder: "Reminder", shortage: "Short delivery" };

export default function TodayPage() {
  const { user } = useMe();
  const { data, error, loading, reload } = useApi<Dashboard>("/v1/dashboard");
  const action = useAction();
  const isManager = user.role === "manager";

  async function trigger(path: string) {
    if (await action.run(() => api<Run>(path, { method: "POST" }), "Run finished: see the steps below")) reload();
  }

  return (
    <>
      <PageHeader
        title="Today"
        subtitle={data ? `${day(data.date)} · what the agent did and what needs you` : "What the agent did and what needs you"}
        actions={isManager && (
          <>
            <Button variant="secondary" size="sm" className="sm:hidden" disabled={action.busy} onClick={() => trigger("/v1/agent/run-morning")}>
              <Play className="size-3.5" /> Run planning
            </Button>
            <Button variant="secondary" size="sm" disabled={action.busy} onClick={() => trigger("/v1/agent/run-followup")}>
              <Truck className="size-3.5" /> Check late deliveries
            </Button>
          </>
        )}
      />
      <div className="space-y-4">
        <GettingStarted manager={isManager} />
        <ErrorNote message={error?.message ?? action.error} />
        {data && !data.google.connected && isManager && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            <span className="flex items-center gap-2"><Mail className="size-4" /> Google isn&apos;t connected, so emails to suppliers can&apos;t be sent yet.</span>
            <Link href="/settings" className="font-medium underline">Connect Google</Link>
          </div>
        )}
        {data?.google.last_error && (
          <ErrorNote message={`Google: ${data.google.last_error}`} />
        )}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat loading={!data} label="Disputed with suppliers" value={data ? etb(data.money.disputed_open) : ""} hint="Overcharges found, not yet credited" icon={FileWarning} />
          <Stat loading={!data} label="Recovered" value={data ? etb(data.money.recovered) : ""} hint="Credits the suppliers issued" icon={BadgeCheck} />
          <Stat loading={!data} label="Unexplained stock gaps" value={data ? etb(data.money.stock_gaps) : ""} hint="From stock counts, awaiting a reason" icon={CircleDollarSign} />
          <Stat loading={!data} label="Orders sent today" value={data ? String(data.counts.orders_sent_today) : ""} hint={data ? (data.counts.decisions === 0 ? "nothing waiting for you" : `${data.counts.decisions} ${data.counts.decisions === 1 ? "decision" : "decisions"} waiting`) : ""} icon={ShoppingCart} />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          {isManager && <Card className="lg:col-span-2">
            <CardHeader title="Needs your decision" description="Sorted by money at stake" />
            {loading ? <LoadingRows /> : data && data.decisions.length === 0 ? (
              <EmptyState icon={BadgeCheck} title="Nothing waiting" description="The agent is handling everything within your rules." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {data?.decisions.map((d) => (
                  <li key={`${d.kind}-${d.id}`}>
                    <Link href={HREF[d.kind](d.id)} className="flex items-start justify-between gap-3 px-5 py-3 hover:bg-slate-50">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <Badge tone={d.kind === "invoice" || d.kind === "gap" ? "danger" : "warn"}>{KIND[d.kind]}</Badge>
                          <p className="truncate text-sm font-medium">{d.title}</p>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">{d.detail}</p>
                      </div>
                      {d.amount !== null && <p className="shrink-0 text-sm font-semibold tabular-nums">{etb(d.amount)}</p>}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>}

          <div className={isManager ? "space-y-4" : "space-y-4 lg:col-span-3"}>
            <Card>
              <CardHeader title="Deliveries due" description="Confirm what actually arrived" />
              {loading ? <LoadingRows rows={2} /> : data && data.deliveries_due.length === 0 ? (
                <p className="px-5 py-4 text-sm text-slate-500">No deliveries due.</p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data?.deliveries_due.map((o) => (
                    <li key={o.id}>
                      <Link href={`/orders/${o.id}`} className="flex items-center justify-between px-5 py-3 text-sm hover:bg-slate-50">
                        <span>#{o.number} · {o.supplier.name}</span>
                        <span className="text-xs text-slate-500">{day(o.expected_delivery)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card>
              <CardHeader title="Low stock" />
              {loading ? <LoadingRows rows={2} /> : data && data.low_stock.length === 0 ? (
                <p className="px-5 py-4 text-sm text-slate-500">Everything is above its safety level.</p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {data?.low_stock.map((i) => (
                    <li key={i.id} className="flex items-center justify-between px-5 py-2.5 text-sm">
                      <span className="flex items-center gap-2"><AlertTriangle className="size-3.5 text-amber-500" /> {i.name}</span>
                      <span className="tabular-nums text-slate-600">{qty(i.on_hand, i.unit)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>

        <Card>
          <CardHeader title="Recent agent runs" description="Scheduled at 07:00 (planning) and 15:00 (late deliveries)" action={<Link href="/activity" className="text-xs font-medium text-brand-700">All activity</Link>} />
          {loading ? <LoadingRows rows={2} /> : data && data.runs.length === 0 ? (
            <EmptyState icon={Boxes} title="No runs yet" description="The first scheduled run happens at 07:00. Managers can also run it now." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data?.runs.slice(0, 3).map((r) => (
                <li key={r.id} className="px-5 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm"><span className="font-medium">{r.trigger === "morning_check" ? "Morning planning" : "Late-delivery check"}</span> · {r.reply}</p>
                    <span className="flex items-center gap-2 text-xs text-slate-500"><StatusBadge status={r.status} /> {dateTime(r.created_at)}</span>
                  </div>
                  {r.steps.length > 0 && (
                    <details className="mt-1 text-xs text-slate-600">
                      <summary className="cursor-pointer select-none text-slate-500 hover:text-slate-800">Show {r.steps.length} steps</summary>
                      <ol className="mt-2 list-decimal space-y-1 pl-5">
                        {r.steps.map((s) => <li key={s.step}>{s.result}</li>)}
                      </ol>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <CardBody className="hidden" />
    </>
  );
}
