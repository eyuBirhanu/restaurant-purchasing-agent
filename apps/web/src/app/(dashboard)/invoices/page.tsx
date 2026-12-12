"use client";

import Link from "next/link";
import { FileSearch } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { dateTime, etb } from "@/lib/format";
import type { Invoice } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { DataTable, type Column } from "@/components/ui/data-table";
import { ErrorNote } from "@/components/ui/feedback";

const COLUMNS: Column<Invoice>[] = [
  { id: "number", header: "Invoice", sort: (i) => i.invoice_number, cell: (i) => <span className="font-medium text-brand-700">{i.invoice_number}</span> },
  { id: "supplier", header: "Supplier", sort: (i) => i.supplier ?? "", cell: (i) => i.supplier },
  { id: "order", header: "Order", hide: "sm", cell: (i) => (i.order ? `#${i.order.number}` : "-") },
  { id: "status", header: "Status", sort: (i) => i.status, cell: (i) => <StatusBadge status={i.credit?.status === "credited" ? "credited" : i.status} /> },
  { id: "billed", header: "Billed", align: "right", sort: (i) => i.invoice_total ?? 0, cell: (i) => etb(i.invoice_total) },
  { id: "disputed", header: "Disputed", align: "right", sort: (i) => i.disputed_total ?? 0, cell: (i) => (i.disputed_total ? <span className="font-medium text-red-700">{etb(i.disputed_total)}</span> : <span className="text-slate-400">-</span>) },
  { id: "checked", header: "Checked", hide: "md", sort: (i) => i.created_at, cell: (i) => <span className="text-xs text-slate-500">{dateTime(i.created_at)}</span> },
];

export default function InvoicesPage() {
  const { data, error, loading } = useApi<{ invoices: Invoice[] }>("/v1/invoices");
  return (
    <>
      <PageHeader title="Invoices" subtitle="Supplier bills checked against what you ordered and received" description="Each invoice is compared with what was ordered and what actually arrived. Differences become a credit request you approve." />
      <ErrorNote message={error?.message} />
      <Card>
        <DataTable rows={data?.invoices} loading={loading} columns={COLUMNS} rowId={(i) => i.id} rowHref={(i) => `/invoices/${i.id}`}
          searchText={(i) => `${i.invoice_number} ${i.supplier ?? ""}`} searchPlaceholder="Search invoices" initialSort={{ id: "checked", desc: true }}
          empty={{ icon: FileSearch, title: "No invoices checked yet", description: "Open a received order and upload a photo of its invoice.",
            action: <Link href="/orders" className="text-sm font-medium text-brand-700">Go to orders →</Link> }} />
      </Card>
    </>
  );
}
