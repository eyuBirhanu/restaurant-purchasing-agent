"use client";

import { useState } from "react";
import { ShoppingCart } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { day, etb } from "@/lib/format";
import type { Order } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { DataTable, type Column } from "@/components/ui/data-table";
import { ErrorNote } from "@/components/ui/feedback";
import { FilterChips } from "@/components/ui/filter-chips";

const FILTERS = [
  ["", "All"], ["awaiting_approval,approved", "Needs approval"], ["sent", "Sent"],
  ["partly_received,received", "Received"], ["closed", "Closed"], ["rejected", "Denied"],
] as const;

function permission(o: Order) {
  if (o.policy?.decision === "policy") return "Within rules";
  if (o.policy?.decision) return `Manager: ${o.policy.decision}`;
  if (o.status === "awaiting_approval") return (o.policy?.reasons ?? [])[0] ?? "Waiting";
  return "-";
}

const COLUMNS: Column<Order>[] = [
  { id: "number", header: "Order", sort: (o) => o.number, cell: (o) => <span className="font-medium text-brand-700">#{o.number} {o.is_emergency && <Badge tone="danger">emergency</Badge>}</span> },
  { id: "supplier", header: "Supplier", sort: (o) => o.supplier.name, cell: (o) => o.supplier.name },
  { id: "status", header: "Status", sort: (o) => o.status, cell: (o) => <StatusBadge status={o.status} /> },
  { id: "delivery", header: "Delivery", sort: (o) => o.expected_delivery ?? "", hide: "sm", cell: (o) => <span className="text-slate-600">{day(o.expected_delivery)}</span> },
  { id: "total", header: "Total", align: "right", sort: (o) => o.total, cell: (o) => etb(o.total) },
  { id: "permission", header: "Permission", hide: "md", cell: (o) => <span className="text-xs text-slate-500">{permission(o)}</span> },
];

export default function OrdersPage() {
  const [filter, setFilter] = useState("");
  const { data, error, loading } = useApi<{ orders: Order[] }>(`/v1/orders?status=${filter}`);
  return (
    <>
      <PageHeader title="Orders" subtitle="Every purchase order, from draft to delivered" description="Every purchase order, why it was made and who allowed it. Orders within your rules are sent automatically; the rest wait for you." />
      <ErrorNote message={error?.message} />
      <Card>
        <DataTable rows={data?.orders} loading={loading} columns={COLUMNS} rowId={(o) => o.id} rowHref={(o) => `/orders/${o.id}`}
          searchText={(o) => `${o.number} ${o.supplier.name} ${o.status}`} searchPlaceholder="Search orders or suppliers"
          toolbar={<FilterChips options={FILTERS} value={filter} onChange={setFilter} />} initialSort={{ id: "number", desc: true }}
          empty={{ icon: ShoppingCart, title: "No orders here", description: "The morning run creates orders when stock will run short." }} />
      </Card>
    </>
  );
}
