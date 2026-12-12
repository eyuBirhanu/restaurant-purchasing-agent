"use client";

import { ClipboardList } from "lucide-react";
import { useState } from "react";
import { useApi } from "@/lib/use-api";
import { etb, qty } from "@/lib/format";
import type { Calculation } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { DataTable, type Column } from "@/components/ui/data-table";
import { ErrorNote, NoticeNote } from "@/components/ui/feedback";
import { FilterChips } from "@/components/ui/filter-chips";
import { Stat } from "@/components/ui/stat";
import { CalculationView } from "@/components/calculation";
import { Drawer } from "@/components/ui/drawer";

type Line = { item_id: string; item: string; unit: string; supplier: string | null; on_hand: number;
  order_quantity: number; unit_price: number; agreed_price: number; calculation: Calculation };

const rise = (l: Line) => (l.agreed_price ? ((l.unit_price - l.agreed_price) / l.agreed_price) * 100 : 0);

const COLUMNS: Column<Line>[] = [
  { id: "item", header: "Item", sort: (l) => l.item, cell: (l) => <span className="font-medium">{l.item}</span> },
  { id: "supplier", header: "Supplier", hide: "md", sort: (l) => l.supplier ?? "", cell: (l) => <span className="text-slate-600">{l.supplier}</span> },
  { id: "stock", header: "In stock", align: "right", sort: (l) => l.on_hand, cell: (l) => qty(l.on_hand, l.unit) },
  { id: "need", header: "Need", align: "right", hide: "sm", sort: (l) => l.calculation.need ?? 0, cell: (l) => qty(l.calculation.need, l.unit) },
  { id: "order", header: "Order", align: "right", sort: (l) => l.order_quantity, cell: (l) => (l.order_quantity > 0 ? <strong>{qty(l.order_quantity, l.unit)}</strong> : <span className="text-slate-400">none</span>) },
  { id: "price", header: "Price", align: "right", hide: "sm", sort: rise, cell: (l) => <>{etb(l.unit_price)} {rise(l) > 0.05 && <Badge tone={rise(l) > 5 ? "danger" : "warn"}>+{rise(l).toFixed(1)}%</Badge>}</> },
];

export default function PlanPage() {
  const { data, error, loading } = useApi<{ date: string; notes: string[]; lines: Line[] }>("/v1/plan");
  const [filter, setFilter] = useState("order");
  const [shown, setShown] = useState<Line | null>(null);
  const toOrder = data?.lines.filter((l) => l.order_quantity > 0) ?? [];
  const rows = filter === "order" ? toOrder : data?.lines;
  return (
    <>
      <PageHeader title="Purchasing plan" subtitle="What to buy before the next delivery, and why" description="Live forecast and order quantities from sales history, holidays and weather. Click a row to see exactly how it was calculated. The 07:00 run turns this into orders and checks your rules." />
      <div className="space-y-4">
        <ErrorNote message={error?.message} />
        {data?.notes.map((n) => <NoticeNote key={n} message={n} />)}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
          <Stat label="Items to order" value={data ? `${toOrder.length} of ${data.lines.length}` : "…"} loading={!data} />
          <Stat label="Estimated cost" value={data ? etb(toOrder.reduce((s, l) => s + l.order_quantity * l.unit_price, 0)) : "…"} loading={!data} />
          <Stat label="Price rises above agreed" value={data ? String(data.lines.filter((l) => rise(l) > 0.05).length) : "…"} loading={!data} />
        </div>
        <Card>
          <DataTable rows={rows} loading={loading} columns={COLUMNS} rowId={(l) => l.item_id} pageSize={15}
            searchText={(l) => `${l.item} ${l.supplier ?? ""}`} searchPlaceholder="Search items"
            toolbar={<FilterChips options={[["order", "To order"], ["all", "All items"]]} value={filter} onChange={setFilter} />}
            onRowClick={setShown}
            empty={{ icon: ClipboardList, title: filter === "order" ? "Nothing to order" : "No items", description: filter === "order" ? "Stock covers the forecast until the next delivery." : "Add items to start planning." }} />
        </Card>
      </div>
      <Drawer open={!!shown} onClose={() => setShown(null)} title={shown ? `${shown.item}: how much to order` : ""}
        subtitle={shown?.supplier ? `From ${shown.supplier}` : undefined}>
        {shown && <CalculationView calc={shown.calculation} unit={shown.unit} />}
      </Drawer>
    </>
  );
}
