"use client";

import Link from "next/link";
import { useState } from "react";
import { ShoppingCart } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { day, etb } from "@/lib/format";
import type { Order } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";
import { cn } from "@/lib/cn";

const FILTERS = [
  ["", "All"], ["awaiting_approval,approved", "Needs approval"], ["sent", "Sent"],
  ["partly_received,received", "Received"], ["closed", "Closed"], ["rejected", "Denied"],
] as const;

export default function OrdersPage() {
  const [filter, setFilter] = useState("");
  const { data, error, loading } = useApi<{ orders: Order[] }>(`/v1/orders?status=${filter}`);
  return (
    <>
      <PageHeader title="Orders" description="Every purchase order, why it was made and who allowed it." />
      <div className="mb-3 flex flex-wrap gap-1.5">
        {FILTERS.map(([value, text]) => (
          <button key={value} onClick={() => setFilter(value)}
            className={cn("rounded-full px-3 py-1 text-xs font-medium ring-1", filter === value ? "bg-brand-600 text-white ring-brand-600" : "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50")}>
            {text}
          </button>
        ))}
      </div>
      <ErrorNote message={error?.message} />
      <Card>
        {loading ? <LoadingRows /> : !data?.orders.length ? (
          <EmptyState icon={ShoppingCart} title="No orders here" description="The morning run creates orders when stock will run short." />
        ) : (
          <Table>
            <THead><tr><Th>Order</Th><Th>Supplier</Th><Th>Status</Th><Th>Delivery</Th><Th className="text-right">Total</Th><Th className="hidden md:table-cell">Permission</Th></tr></THead>
            <tbody>
              {data.orders.map((o) => (
                <tr key={o.id} className="hover:bg-slate-50">
                  <Td><Link href={`/orders/${o.id}`} className="font-medium text-brand-700 hover:underline">#{o.number}</Link></Td>
                  <Td>{o.supplier.name}</Td>
                  <Td><StatusBadge status={o.status} /></Td>
                  <Td className="text-slate-600">{day(o.expected_delivery)}</Td>
                  <Td className="text-right tabular-nums">{etb(o.total)}</Td>
                  <Td className="hidden text-xs text-slate-500 md:table-cell">
                    {o.policy?.decision === "policy" ? "Within rules" : o.policy?.decision ? `Manager: ${o.policy.decision}` : o.status === "awaiting_approval" ? (o.policy?.reasons ?? [])[0] : "-"}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
