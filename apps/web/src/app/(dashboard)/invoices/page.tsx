"use client";

import Link from "next/link";
import { FileSearch } from "lucide-react";
import { useApi } from "@/lib/use-api";
import { dateTime, etb } from "@/lib/format";
import type { Invoice } from "@/lib/types";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";

export default function InvoicesPage() {
  const { data, error, loading } = useApi<{ invoices: Invoice[] }>("/v1/invoices");
  return (
    <>
      <PageHeader title="Invoice check" description="Each invoice compared with what was ordered and what actually arrived." />
      <ErrorNote message={error?.message} />
      <Card>
        {loading ? <LoadingRows /> : !data?.invoices.length ? (
          <EmptyState icon={FileSearch} title="No invoices checked yet"
            description="Open a received order and upload a photo of its invoice. Order #1 from Merkato Wholesale is waiting."
            action={<Link href="/orders?status=partly_received" className="text-sm font-medium text-brand-700">Go to orders →</Link>} />
        ) : (
          <Table>
            <THead><tr><Th>Invoice</Th><Th>Supplier</Th><Th>Order</Th><Th>Status</Th><Th className="text-right">Billed</Th><Th className="text-right">Disputed</Th><Th className="hidden md:table-cell">Checked</Th></tr></THead>
            <tbody>
              {data.invoices.map((i) => (
                <tr key={i.id} className="hover:bg-slate-50">
                  <Td><Link href={`/invoices/${i.id}`} className="font-medium text-brand-700 hover:underline">{i.invoice_number}</Link></Td>
                  <Td>{i.supplier}</Td>
                  <Td>{i.order ? `#${i.order.number}` : "-"}</Td>
                  <Td><StatusBadge status={i.credit?.status === "credited" ? "credited" : i.status} /></Td>
                  <Td className="text-right tabular-nums">{etb(i.invoice_total)}</Td>
                  <Td className="text-right font-medium tabular-nums text-red-700">{i.disputed_total ? etb(i.disputed_total) : "-"}</Td>
                  <Td className="hidden text-xs text-slate-500 md:table-cell">{dateTime(i.created_at)}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </>
  );
}
