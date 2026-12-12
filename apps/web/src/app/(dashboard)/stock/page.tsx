"use client";

import { useState } from "react";
import { Boxes, ClipboardCheck, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, etb, qty } from "@/lib/format";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardHeader } from "@/components/ui/card";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { DataTable } from "@/components/ui/data-table";
import { FilterChips } from "@/components/ui/filter-chips";
import { InlineNumber } from "@/components/ui/inline-number";

type Item = { id: string; name: string; unit: string; category: string; on_hand: number; safety_stock: number;
  pack_size: number; unit_cost: number; supplier: string | null; low: boolean };
type Count = { id: string; item: string; unit: string; counted_on: string; expected: number; counted: number;
  gap: number; gap_value: number; status: string; reason: string | null; note: string | null; counted_by: string; created_at: string };

const REASONS = [["recount", "Counted again"], ["waste", "Unrecorded waste"], ["staff_meal", "Staff meals"], ["investigate", "Investigate later"]];

export default function StockPage() {
  const { user } = useMe();
  const items = useApi<{ items: Item[] }>("/v1/items");
  const [stockFilter, setStockFilter] = useState("all");
  const counts = useApi<{ counts: Count[] }>("/v1/counts");
  const suggested = useApi<{ items: { item_id: string; item: string; unit: string; reason: string }[] }>("/v1/counts/suggested");
  const act = useAction();
  const [itemId, setItemId] = useState("");
  const [value, setValue] = useState("");
  const [mode, setMode] = useState<"count" | "waste">("count");
  const [result, setResult] = useState<Count | null>(null);
  const selected = items.data?.items.find((i) => i.id === itemId);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!itemId || value === "") return;
    if (mode === "count") {
      const r = await act.run(() => api<Count>("/v1/counts", { method: "POST", json: { item_id: itemId, counted: Number(value) } }));
      if (r) setResult(r);
    } else {
      const r = await act.run(() => api("/v1/movements", { method: "POST", json: { item_id: itemId, quantity: Number(value), reason: "waste" } }), "Waste recorded");
      if (r) setResult(null);
    }
    setValue("");
    items.reload();
    counts.reload();
    suggested.reload();
  }
  async function resolve(id: string, reason: string) {
    if (await act.run(() => api(`/v1/counts/${id}/resolve`, { method: "POST", json: { reason } }), "Gap explained")) counts.reload();
  }

  return (
    <>
      <PageHeader title="Stock & counts" subtitle="What is on the shelf, and counts that check it" description="Stock is a ledger: sales, deliveries, waste and counts. A count shows what's missing, in birr." />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader title={mode === "count" ? "Quick count" : "Record waste"} description={mode === "count" ? "Count an item on the shelf" : "Spoiled or thrown away"} />
          <form onSubmit={submit} className="space-y-3 px-5 py-4">
            {mode === "count" && !!suggested.data?.items.length && (
              <div className="rounded-md bg-brand-50 p-3">
                <p className="text-xs font-medium text-brand-800">Count these today: most value at risk</p>
                <div className="mt-2 space-y-1.5">
                  {suggested.data.items.map((c) => (
                    <button type="button" key={c.item_id} onClick={() => setItemId(c.item_id)}
                      className={`block w-full rounded-md bg-white px-2.5 py-1.5 text-left text-sm ring-1 ${itemId === c.item_id ? "ring-brand-600" : "ring-slate-200"}`}>
                      <span className="font-medium">{c.item}</span>
                      <span className="block text-[11px] text-slate-500">{c.reason}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
            <div className="grid grid-cols-2 gap-1 rounded-md bg-slate-100 p-1 text-xs">
              {(["count", "waste"] as const).map((m) => (
                <button type="button" key={m} onClick={() => setMode(m)} className={`rounded py-1.5 font-medium ${mode === m ? "bg-white shadow-sm" : "text-slate-500"}`}>
                  {m === "count" ? "Count" : "Waste"}
                </button>
              ))}
            </div>
            <select value={itemId} onChange={(e) => setItemId(e.target.value)} required className="h-11 w-full rounded-md border border-slate-300 px-3 text-sm">
              <option value="">Choose an item…</option>
              {items.data?.items.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
            </select>
            <div className="flex items-center gap-2">
              <input type="number" inputMode="decimal" min={0} step="any" value={value} onChange={(e) => setValue(e.target.value)} required
                placeholder={mode === "count" ? "How much is there?" : "How much was thrown away?"} className="h-11 flex-1 rounded-md border border-slate-300 px-3 text-sm" />
              <span className="w-12 text-sm text-slate-500">{selected?.unit}</span>
            </div>
            <ErrorNote message={act.error} />
            <Button type="submit" className="h-11 w-full" disabled={act.busy}>
              {mode === "count" ? <><ClipboardCheck className="size-4" /> Save count</> : <><Trash2 className="size-4" /> Record waste</>}
            </Button>
            {result && (
              <div className={`rounded-md p-3 text-sm ${result.gap < 0 ? "bg-red-50 text-red-800" : "bg-green-50 text-green-800"}`}>
                {result.gap < 0
                  ? <>{result.item} is <strong>{qty(Math.abs(result.gap), result.unit)}</strong> below expected (<strong>{etb(Math.abs(result.gap_value))}</strong>). Expected {qty(result.expected, result.unit)}, counted {qty(result.counted, result.unit)}. No recorded waste explains it; please confirm below.</>
                  : <>{result.item}: count saved. Matches the ledger{result.gap > 0 ? ` (+${qty(result.gap, result.unit)})` : ""}.</>}
              </div>
            )}
          </form>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Stock gaps" description="Never called theft: recipes, waste and counting errors all cause gaps." />
          {counts.loading ? <LoadingRows /> : !counts.data?.counts.some((c) => c.gap !== 0) ? (
            <EmptyState icon={ClipboardCheck} title="No gaps" description="Counts match what the ledger expects." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {counts.data.counts.filter((c) => c.gap !== 0).map((c) => (
                <li key={c.id} className="px-5 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm"><strong>{c.item}</strong>: expected {qty(c.expected, c.unit)}, counted {qty(c.counted, c.unit)} ·{" "}
                      <span className={c.gap < 0 ? "font-medium text-red-700" : "text-green-700"}>{qty(c.gap, c.unit)} ({etb(c.gap_value)})</span></p>
                    <StatusBadge status={c.status} />
                  </div>
                  <p className="text-xs text-slate-500">{dateTime(c.created_at)} · {c.counted_by}{c.reason && ` · reason: ${REASONS.find((r) => r[0] === c.reason)?.[1]}`}</p>
                  {c.status === "open" && user.role === "manager" && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {REASONS.map(([r, text]) => <Button key={r} size="sm" variant="secondary" disabled={act.busy} onClick={() => resolve(c.id, r)}>{text}</Button>)}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card className="mt-4">
        <CardHeader title="Stock levels" />
        <DataTable loading={items.loading} rowId={(i) => i.id} pageSize={15}
          searchText={(i) => `${i.name} ${i.category} ${i.supplier ?? ""}`} searchPlaceholder="Search items"
          toolbar={<FilterChips options={[["all", "All"], ["low", "Low stock"]]} value={stockFilter} onChange={setStockFilter} />}
          initialSort={{ id: "name" }}
          empty={{ icon: Boxes, title: stockFilter === "low" ? "Nothing is low" : "No items", description: stockFilter === "low" ? "Every item is above its safety level." : "Items appear here once added." }}
          columns={[
            { id: "name", header: "Item", sort: (i) => i.name, cell: (i) => <span className="font-medium">{i.name} {i.low && <Badge tone="warn">low</Badge>}</span> },
            { id: "category", header: "Category", hide: "md", sort: (i) => i.category, cell: (i) => <span className="capitalize text-slate-500">{i.category}</span> },
            { id: "stock", header: "In stock", align: "right", sort: (i) => i.on_hand, cell: (i) => qty(i.on_hand, i.unit) },
            { id: "safety", header: "Safety level", align: "right", sort: (i) => i.safety_stock, cell: (i) => (
              <InlineNumber value={i.safety_stock} display={qty(i.safety_stock, i.unit)} label={`${i.name} safety level`} editable={user.role === "manager"}
                success={`${i.name}: safety level saved`} suffix={i.unit} onSave={(v) => api(`/v1/items/${i.id}`, { method: "PATCH", json: { safety_stock: v } })} />
            ) },
            { id: "pack", header: "Pack", align: "right", hide: "sm", sort: (i) => i.pack_size, cell: (i) => (
              <InlineNumber value={i.pack_size} display={qty(i.pack_size, i.unit)} label={`${i.name} pack size`} editable={user.role === "manager"} min={0.001}
                success={`${i.name}: pack size saved`} suffix={i.unit} onSave={(v) => api(`/v1/items/${i.id}`, { method: "PATCH", json: { pack_size: v } })} />
            ) },
            { id: "cost", header: "Cost", align: "right", hide: "sm", sort: (i) => i.unit_cost, cell: (i) => `${etb(i.unit_cost)}/${i.unit}` },
            { id: "supplier", header: "Supplier", hide: "md", sort: (i) => i.supplier ?? "", cell: (i) => <span className="text-slate-600">{i.supplier}</span> },
          ]}
          rows={stockFilter === "low" ? items.data?.items.filter((i) => i.low) : items.data?.items} />
      </Card>
    </>
  );
}
