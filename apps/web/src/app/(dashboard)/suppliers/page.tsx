"use client";

import { useState } from "react";
import { Plus, Truck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AddSupplier } from "@/components/add-supplier";
import { useApi } from "@/lib/use-api";
import { etb } from "@/lib/format";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { InlineNumber } from "@/components/ui/inline-number";
import { useMe } from "@/components/auth";
import { api } from "@/lib/api";

type Supplier = { id: string; name: string; email: string; lead_time_days: number; approved: boolean;
  prices: { item: string; item_id: string; unit: string; quoted: number; agreed: number }[] };

export default function SuppliersPage() {
  const { user } = useMe();
  const { data, error, loading } = useApi<{ suppliers: Supplier[] }>("/v1/suppliers");
  const [adding, setAdding] = useState(false);
  return (
    <>
      <PageHeader title="Suppliers" subtitle="Who you buy from, and the prices you agreed" description="Agreed prices are what the invoice check compares against. Quoted prices above them are flagged. Click the pencil to change an agreed price."
        actions={user.role === "manager" && !adding && <Button onClick={() => setAdding(true)}><Plus className="size-4" /> Add supplier</Button>} />
      <ErrorNote message={error?.message} />
      {adding && <AddSupplier onClose={() => setAdding(false)} />}
      {loading ? <Card><LoadingRows /></Card> : !data?.suppliers.length ? (
        <Card><EmptyState icon={Truck} title="No suppliers" description="Add your first supplier with the button above." /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.suppliers.map((s) => (
            <Card key={s.id}>
              <CardHeader title={s.name} description={`${s.email} · delivers in ${s.lead_time_days} ${s.lead_time_days === 1 ? "day" : "days"}`}
                action={<Badge tone={s.approved ? "ok" : "warn"}>{s.approved ? "approved" : "not approved"}</Badge>} />
              <div className="overflow-x-auto"><table className="w-full min-w-[420px] text-sm">
                <thead className="text-xs text-slate-500"><tr><th className="px-5 py-2 text-left font-medium">Item</th><th className="py-2 text-right font-medium">Agreed</th><th className="px-5 py-2 text-right font-medium">Quoted today</th></tr></thead>
                <tbody>
                  {s.prices.map((p) => {
                    const rise = p.agreed ? ((p.quoted - p.agreed) / p.agreed) * 100 : 0;
                    return (
                      <tr key={p.item} className="border-t border-slate-100">
                        <td className="px-5 py-2">{p.item}</td>
                        <td className="py-2 text-right tabular-nums">
                          <InlineNumber value={p.agreed} display={<>{etb(p.agreed)}/{p.unit}</>} label={`${p.item} agreed price`} min={0.01}
                            editable={user.role === "manager"} success={`${p.item} from ${s.name}: agreed price saved`} suffix="ETB"
                            onSave={(v) => api(`/v1/suppliers/${s.id}/prices/${p.item_id}`, { method: "PATCH", json: { agreed_price: v } })} />
                        </td>
                        <td className="px-5 py-2 text-right tabular-nums">{etb(p.quoted)} {rise > 0.05 && <Badge tone="danger">+{rise.toFixed(1)}%</Badge>}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table></div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
