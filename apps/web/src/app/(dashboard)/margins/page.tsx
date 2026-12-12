"use client";

import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight, Percent, Plus, Trash2 } from "lucide-react";
import { api, ApiRequestError } from "@/lib/api";
import { notifyDataChanged, useApi } from "@/lib/use-api";
import { etb, qty } from "@/lib/format";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { InlineNumber } from "@/components/ui/inline-number";
import { Table, Td, Th, THead } from "@/components/ui/table";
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
  const [open, setOpen] = useState<string | null>(null);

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
      <PageHeader title="Dish margins" description="Food cost per dish from recipes and agreed prices. Disputed invoice prices never count as cost." />
      <ErrorNote message={error?.message} />
      {data && (
        <p className="mb-3 text-sm text-slate-600">
          Target: food cost at most <strong>{data.target_food_cost_pct}%</strong> of the menu price (change it in Rules &amp; settings). &ldquo;If accepted&rdquo; shows what today&apos;s supplier quotes would do.
          {isManager && " Open a dish to edit its recipe; click the pencil to change a menu price."}
        </p>
      )}
      <Card>
        {loading ? <LoadingRows /> : !data?.dishes.length ? (
          <EmptyState icon={Percent} title="No dishes" description="Add menu items with recipes." />
        ) : (
          <Table>
            <THead><tr><Th className="w-8" /><Th>Dish</Th><Th className="text-right">Price</Th><Th className="text-right">Food cost</Th><Th className="text-right">Cost %</Th><Th className="text-right">Margin</Th><Th className="hidden text-right md:table-cell">If quotes accepted</Th><Th className="hidden text-right md:table-cell">Per week</Th></tr></THead>
            <tbody>
              {data.dishes.map((d) => {
                const delta = (d.quoted_cost - d.cost) * d.portions_per_week;
                return (
                  <Fragment key={d.id}>
                    <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === d.id ? null : d.id)} aria-expanded={open === d.id}>
                      <Td>{open === d.id ? <ChevronDown className="size-4 text-slate-400" /> : <ChevronRight className="size-4 text-slate-400" />}</Td>
                      <Td className="font-medium">{d.dish}</Td>
                      <Td className="text-right tabular-nums">
                        <InlineNumber value={d.price} display={etb(d.price)} label={`${d.dish} menu price`} editable={isManager} min={0.01}
                          success={`${d.dish}: menu price saved`} suffix="ETB"
                          onSave={(v) => api(`/v1/menu/${d.id}`, { method: "PATCH", json: { price: v } })} />
                      </Td>
                      <Td className="text-right tabular-nums">{etb(d.cost, 2)}</Td>
                      <Td className="text-right tabular-nums">{d.over_target ? <Badge tone="danger">{d.food_cost_pct}%</Badge> : `${d.food_cost_pct}%`}</Td>
                      <Td className="text-right tabular-nums">{etb(d.margin, 2)}</Td>
                      <Td className="hidden text-right tabular-nums md:table-cell">
                        {d.quoted_cost !== d.cost ? <span className="text-red-700">{d.quoted_food_cost_pct}% ({etb(delta)}/week)</span> : <span className="text-slate-400">no change</span>}
                      </Td>
                      <Td className="hidden text-right tabular-nums text-slate-500 md:table-cell">{d.portions_per_week} sold</Td>
                    </tr>
                    {open === d.id && (
                      <tr><td colSpan={8} className="border-b border-slate-100 bg-slate-50/50 px-6 py-3">
                        <p className="mb-1 text-xs font-medium text-slate-500">Recipe, per portion</p>
                        <table className="w-full max-w-xl text-xs">
                          <tbody>
                            {d.ingredients.map((g) => (
                              <tr key={g.item_id} className="border-b border-slate-100">
                                <td className="py-1">{g.item}</td>
                                <td className="text-right tabular-nums">
                                  <InlineNumber value={g.quantity} display={qty(g.quantity, g.unit)} label={`${g.item} per portion`} editable={isManager} min={0.0001}
                                    success={`${d.dish}: recipe saved`} suffix={g.unit} onSave={(v) => setRecipe(d, g.item_id, v)} />
                                </td>
                                <td className="text-right tabular-nums">× {etb(g.price, 2)}</td>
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
                      </td></tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
