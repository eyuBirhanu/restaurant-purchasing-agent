"use client";

import { useState } from "react";
import { Plus, Trash2, X } from "lucide-react";
import { api } from "@/lib/api";
import { notifyDataChanged, useAction, useApi } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

type Item = { id: string; name: string; unit: string };
type Line = { item_id: string; price: string };

const field = "h-9 w-full rounded-md border border-slate-200 bg-white px-3 text-sm outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-600/15";

/** "Add supplier": name, email, delivery days, approval and the items they sell with prices. */
export function AddSupplier({ onClose }: { onClose: () => void }) {
  const { data } = useApi<{ items: Item[] }>("/v1/items");
  const { busy, error, run } = useAction();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [days, setDays] = useState("1");
  const [approved, setApproved] = useState(true);
  const [lines, setLines] = useState<Line[]>([{ item_id: "", price: "" }]);
  const items = data?.items ?? [];

  function setLine(i: number, patch: Partial<Line>) {
    setLines((all) => all.map((l, j) => (j === i ? { ...l, ...patch } : l)));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const prices = lines.filter((l) => l.item_id && Number(l.price) > 0).map((l) => ({ item_id: l.item_id, price: Number(l.price) }));
    const ok = await run(
      () => api("/v1/suppliers", { method: "POST", json: { name, email, lead_time_days: Number(days), approved, prices } }),
      `${name.trim()} added as a supplier`,
    );
    if (ok) {
      notifyDataChanged();
      onClose();
    }
  }

  return (
    <Card className="mb-4">
      <form onSubmit={submit} className="space-y-4 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Add a supplier</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"><X className="size-4" /></button>
        </div>
        <div className="grid gap-3 sm:grid-cols-[2fr_2fr_1fr]">
          <label className="text-xs font-medium text-slate-600">Name
            <input className={`${field} mt-1`} value={name} onChange={(e) => setName(e.target.value)} required minLength={2} maxLength={120} placeholder="Ayele Vegetable Store" />
          </label>
          <label className="text-xs font-medium text-slate-600">Email for orders
            <input className={`${field} mt-1`} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="orders@supplier.com" />
          </label>
          <label className="text-xs font-medium text-slate-600">Delivers in (days)
            <input className={`${field} mt-1`} type="number" min={0} max={30} value={days} onChange={(e) => setDays(e.target.value)} required />
          </label>
        </div>
        <div>
          <p className="mb-1 text-xs font-medium text-slate-600">Items and agreed prices</p>
          <div className="space-y-2">
            {lines.map((l, i) => {
              const unit = items.find((x) => x.id === l.item_id)?.unit;
              return (
                <div key={i} className="flex items-center gap-2">
                  <select className={field} value={l.item_id} onChange={(e) => setLine(i, { item_id: e.target.value })} aria-label="Item">
                    <option value="">Choose an item…</option>
                    {items.map((x) => <option key={x.id} value={x.id} disabled={lines.some((o, j) => j !== i && o.item_id === x.id)}>{x.name}</option>)}
                  </select>
                  <div className="relative w-44 shrink-0">
                    <input className={`${field} pr-14`} type="number" min={0.01} step="any" inputMode="decimal" value={l.price} onChange={(e) => setLine(i, { price: e.target.value })} placeholder="Price" aria-label="Price in ETB" required={!!l.item_id} />
                    <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs text-slate-400">ETB{unit ? `/${unit}` : ""}</span>
                  </div>
                  <button type="button" onClick={() => setLines((all) => all.length > 1 ? all.filter((_, j) => j !== i) : [{ item_id: "", price: "" }])} aria-label="Remove item" className="rounded p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"><Trash2 className="size-4" /></button>
                </div>
              );
            })}
          </div>
          <button type="button" onClick={() => setLines((all) => [...all, { item_id: "", price: "" }])} className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"><Plus className="size-3.5" /> Add another item</button>
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={approved} onChange={(e) => setApproved(e.target.checked)} className="size-4 accent-brand-600" />
          Approved: orders within your rules can be sent to them automatically
        </label>
        {error && <p className="text-sm text-danger">{error}</p>}
        <div className="flex gap-2">
          <Button type="submit" disabled={busy}>{busy ? "Adding…" : "Add supplier"}</Button>
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}
