"use client";

import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight, Percent } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { etb, qty } from "@/lib/format";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";

type Dish = {
  dish: string; price: number; cost: number; food_cost_pct: number; margin: number; portions_per_week: number;
  over_target: boolean; quoted_cost: number; quoted_food_cost_pct: number;
  ingredients: { item: string; quantity: number; unit: string; price: number; cost: number }[];
};

export default function MarginsPage() {
  const { data, error, loading } = useApi<{ target_food_cost_pct: number; dishes: Dish[] }>("/v1/margins");
  const [open, setOpen] = useState<string | null>(null);
  return (
    <>
      <PageHeader title="Dish margins" description="Food cost per dish from recipes and agreed prices. Disputed invoice prices never count as cost." />
      <ErrorNote message={error?.message} />
      {data && <p className="mb-3 text-sm text-slate-600">Target: food cost at most <strong>{data.target_food_cost_pct}%</strong> of the menu price (change it in Rules &amp; settings). &ldquo;If accepted&rdquo; shows what today&apos;s supplier quotes would do.</p>}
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
                  <Fragment key={d.dish}>
                    <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === d.dish ? null : d.dish)}>
                      <Td>{open === d.dish ? <ChevronDown className="size-4 text-slate-400" /> : <ChevronRight className="size-4 text-slate-400" />}</Td>
                      <Td className="font-medium">{d.dish}</Td>
                      <Td className="text-right tabular-nums">{etb(d.price)}</Td>
                      <Td className="text-right tabular-nums">{etb(d.cost, 2)}</Td>
                      <Td className="text-right tabular-nums">{d.over_target ? <Badge tone="danger">{d.food_cost_pct}%</Badge> : `${d.food_cost_pct}%`}</Td>
                      <Td className="text-right tabular-nums">{etb(d.margin, 2)}</Td>
                      <Td className="hidden text-right tabular-nums md:table-cell">
                        {d.quoted_cost !== d.cost ? <span className="text-red-700">{d.quoted_food_cost_pct}% ({etb(delta)}/week)</span> : <span className="text-slate-400">no change</span>}
                      </Td>
                      <Td className="hidden text-right tabular-nums text-slate-500 md:table-cell">{d.portions_per_week} sold</Td>
                    </tr>
                    {open === d.dish && (
                      <tr><td colSpan={8} className="border-b border-slate-100 bg-slate-50/50 px-6 py-3">
                        <table className="w-full max-w-lg text-xs">
                          <tbody>
                            {d.ingredients.map((i) => (
                              <tr key={i.item} className="border-b border-slate-100"><td className="py-1">{i.item}</td><td className="text-right tabular-nums">{qty(i.quantity, i.unit)}</td><td className="text-right tabular-nums">× {etb(i.price, 2)}</td><td className="text-right tabular-nums">= {etb(i.cost, 2)}</td></tr>
                            ))}
                          </tbody>
                        </table>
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
