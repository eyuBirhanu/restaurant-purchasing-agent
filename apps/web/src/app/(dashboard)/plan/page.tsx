"use client";

import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight, ClipboardList } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { etb, qty } from "@/lib/format";
import type { Calculation } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { EmptyState } from "@/components/ui/empty-state";
import { Table, Td, Th, THead } from "@/components/ui/table";
import { CalculationView } from "@/components/calculation";

type Line = { item_id: string; item: string; unit: string; supplier: string | null; on_hand: number;
  order_quantity: number; unit_price: number; agreed_price: number; calculation: Calculation };

export default function PlanPage() {
  const { data, error, loading } = useApi<{ date: string; notes: string[]; lines: Line[] }>("/v1/plan");
  const [open, setOpen] = useState<string | null>(null);
  const toOrder = data?.lines.filter((l) => l.order_quantity > 0) ?? [];
  return (
    <>
      <PageHeader title="Purchasing plan" description="Live forecast and order quantities. Click a row to see exactly how it was calculated." />
      <div className="space-y-3">
        <ErrorNote message={error?.message} />
        {data?.notes.map((n) => <ErrorNote key={n} message={n} />)}
        {data && (
          <p className="text-sm text-slate-600">
            {toOrder.length} of {data.lines.length} items need ordering · estimated{" "}
            <strong>{etb(toOrder.reduce((s, l) => s + l.order_quantity * l.unit_price, 0))}</strong>. The 07:00 run turns this into orders and checks your rules.
          </p>
        )}
        <Card>
          {loading ? <LoadingRows rows={8} /> : !data?.lines.length ? (
            <EmptyState icon={ClipboardList} title="No items" description="Add items to start planning." />
          ) : (
            <Table>
              <THead><tr><Th className="w-8" /><Th>Item</Th><Th>Supplier</Th><Th className="text-right">In stock</Th><Th className="text-right">Need until next delivery</Th><Th className="text-right">Order</Th><Th className="text-right">Price</Th></tr></THead>
              <tbody>
                {data.lines.map((l) => {
                  const rise = l.agreed_price ? ((l.unit_price - l.agreed_price) / l.agreed_price) * 100 : 0;
                  return (
                    <Fragment key={l.item_id}>
                      <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(open === l.item_id ? null : l.item_id)}>
                        <Td>{open === l.item_id ? <ChevronDown className="size-4 text-slate-400" /> : <ChevronRight className="size-4 text-slate-400" />}</Td>
                        <Td className="font-medium">{l.item}</Td>
                        <Td className="text-slate-600">{l.supplier}</Td>
                        <Td className="text-right tabular-nums">{qty(l.on_hand, l.unit)}</Td>
                        <Td className="text-right tabular-nums">{qty(l.calculation.need, l.unit)}</Td>
                        <Td className="text-right tabular-nums">{l.order_quantity > 0 ? <strong>{qty(l.order_quantity, l.unit)}</strong> : <span className="text-slate-400">none</span>}</Td>
                        <Td className="text-right tabular-nums">
                          {etb(l.unit_price)} {rise > 0.05 && <Badge tone={rise > 5 ? "danger" : "warn"}>+{rise.toFixed(1)}%</Badge>}
                        </Td>
                      </tr>
                      {open === l.item_id && (
                        <tr><td colSpan={7} className="border-b border-slate-100 bg-slate-50/50 px-6 py-4"><CalculationView calc={l.calculation} unit={l.unit} /></td></tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </Table>
          )}
        </Card>
      </div>
    </>
  );
}
