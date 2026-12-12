"use client";

import { useState } from "react";
import { Percent, Plus, Trash2 } from "lucide-react";
import { api, ApiRequestError } from "@/lib/api";
import { notifyDataChanged, useApi } from "@/lib/use-api";
import { etb, qty } from "@/lib/format";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorNote } from "@/components/ui/feedback";
import { InlineNumber } from "@/components/ui/inline-number";
import { DataTable } from "@/components/ui/data-table";
import { toast } from "@/components/ui/toast";

type Ingredient = { item: string; item_id: string; quantity: number; unit: string; price: number; cost: number };
type Dish = {
  id: string; dish: string; price: number; cost: number; food_cost_pct: number; margin: number; portions_per_week: number;
  over_target: boolean; quoted_cost: number; quoted_food_cost_pct: number; ingredients: Ingredient[];
};
type Item = { id: string; name: string; unit: string };

function setRecipe(dish: Dish, itemId: string, quantity: number) {
  return api(`/v1/menu/${dish.id}/recipe`, { method: "PUT", json: { item_id: itemId, quantity } });
}

function AddIngredient({ dish, items }: { dish: Dish; items: Item[] }) {
  const [itemId, setItemId] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const options = items.filter((i) => !dish.ingredients.some((g) => g.item_id === i.id));
  const unit = items.find((i) => i.id === itemId)?.unit;
  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!itemId || !(Number(amount) > 0)) return;
    setBusy(true);
    try {
      await setRecipe(dish, itemId, Number(amount));
      toast(`${dish.dish}: ingredient added`);
      setItemId(""); setAmount("");
      notifyDataChanged();
    } catch (err) {
      toast(err instanceof ApiRequestError ? err.message : "Couldn't save.", "error");
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={add} className="mt-2 flex flex-wrap items-center gap-2 text-xs">
      <select value={itemId} onChange={(e) => setItemId(e.target.value)} aria-label="Ingredient" className="h-8 rounded border border-slate-300 bg-white px-2">
        <option value="">Add an ingredient…</option>
        {options.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
      </select>
      <input type="number" step="any" min="0" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="per portion" aria-label="Quantity per portion"
        className="h-8 w-28 rounded border border-slate-300 px-2 text-right" />
      {unit && <span className="text-slate-500">{unit}</span>}
      <Button size="sm" variant="secondary" disabled={busy || !itemId || !(Number(amount) > 0)}><Plus className="size-3.5" /> Add</Button>
    </form>
  );
}

export default function MarginsPage() {
  const { user } = useMe();
  const isManager = user.role === "manager";
  const { data, error, loading } = useApi<{ target_food_cost_pct: number; dishes: Dish[] }>("/v1/margins");
  const items = useApi<{ items: Item[] }>(isManager ? "/v1/items" : null);

  async function remove(d: Dish, g: Ingredient) {
    try {
      await setRecipe(d, g.item_id, 0);
      toast(`${d.dish}: ${g.item} removed`);
      notifyDataChanged();
    } catch (err) {
      toast(err instanceof ApiRequestError ? err.message : "Couldn't save.", "error");
    }
  }

  return (
    <>
      <PageHeader title="Dish margins" subtitle="What each dish costs to make, and what you keep" description={'Food cost per dish from recipes and agreed prices; disputed invoice prices never count. "If quotes accepted" shows what today\'s supplier quotes would do. Open a dish to edit its recipe; use the pencil to change a menu price. Change the target in Rules & settings.'} />
      <ErrorNote message={error?.message} />
      {data && (
        <p className="mb-3 text-sm text-slate-600">Target food cost: <strong>{data.target_food_cost_pct}%</strong> of the menu price · {data.dishes.filter((d) => d.over_target).length} dish(es) above it</p>
      )}
      <Card>
        <DataTable rows={data?.dishes} loading={loading} rowId={(d) => d.id} initialSort={{ id: "pct", desc: true }}
          searchText={(d) => `${d.dish} ${d.ingredients.map((g) => g.item).join(" ")}`} searchPlaceholder="Search dishes or ingredients"
          rowClassName={(d) => (d.over_target ? "bg-red-50/40" : undefined)}
          empty={{ icon: Percent, title: "No dishes", description: "Add menu items with recipes." }}
          columns={[
            { id: "dish", header: "Dish", sort: (d) => d.dish, cell: (d) => <span className="font-medium">{d.dish}</span> },
            { id: "price", header: "Price", align: "right", sort: (d) => d.price, cell: (d) => (
              <InlineNumber value={d.price} display={etb(d.price)} label={`${d.dish} menu price`} editable={isManager} min={0.01}
                success={`${d.dish}: menu price saved`} suffix="ETB" onSave={(v) => api(`/v1/menu/${d.id}`, { method: "PATCH", json: { price: v } })} />
            ) },
            { id: "cost", header: "Food cost", align: "right", sort: (d) => d.cost, cell: (d) => etb(d.cost, 2) },
            { id: "pct", header: "Cost %", align: "right", sort: (d) => d.food_cost_pct, cell: (d) => (d.over_target ? <Badge tone="danger">{d.food_cost_pct}%</Badge> : `${d.food_cost_pct}%`) },
            { id: "margin", header: "Margin", align: "right", hide: "sm", sort: (d) => d.margin, cell: (d) => etb(d.margin, 2) },
            { id: "quoted", header: "If quotes accepted", align: "right", hide: "md", sort: (d) => d.quoted_food_cost_pct, cell: (d) => {
              const delta = (d.quoted_cost - d.cost) * d.portions_per_week;
              return d.quoted_cost !== d.cost ? <span className="text-red-700">{d.quoted_food_cost_pct}% ({etb(delta)}/week)</span> : <span className="text-slate-400">no change</span>;
            } },
            { id: "week", header: "Per week", align: "right", hide: "md", sort: (d) => d.portions_per_week, cell: (d) => <span className="text-slate-500">{d.portions_per_week} sold</span> },
          ]}
          expand={(d) => (
            <div>
              <p className="mb-1 text-xs font-medium text-slate-500">Recipe, per portion</p>
              <table className="w-full max-w-xl text-xs">
                <tbody>
                  {d.ingredients.map((g) => (
                    <tr key={g.item_id} className="border-b border-slate-100">
                      <td className="py-1.5">{g.item}</td>
                      <td className="text-right tabular-nums">
                        <InlineNumber value={g.quantity} display={qty(g.quantity, g.unit)} label={`${g.item} per portion`} editable={isManager} min={0.0001}
                          success={`${d.dish}: recipe saved`} suffix={g.unit} onSave={(v) => setRecipe(d, g.item_id, v)} />
                      </td>
                      <td className="text-right tabular-nums text-slate-500">× {etb(g.price, 2)}</td>
                      <td className="text-right tabular-nums">= {etb(g.cost, 2)}</td>
                      {isManager && (
                        <td className="w-8 text-right">
                          {d.ingredients.length > 1 && (
                            <button onClick={() => remove(d, g)} className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-700" aria-label={`Remove ${g.item}`} title={`Remove ${g.item}`}>
                              <Trash2 className="size-3.5" />
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
              {isManager && items.data && <AddIngredient dish={d} items={items.data.items} />}
            </div>
          )} />
      </Card>
    </>
  );
}
