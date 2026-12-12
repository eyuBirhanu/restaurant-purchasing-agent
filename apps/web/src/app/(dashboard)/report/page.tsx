"use client";

import { useState } from "react";
import { BadgeCheck, CircleDollarSign, FileWarning, Mail, ShoppingCart } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { day, etb } from "@/lib/format";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardHeader } from "@/components/ui/card";
import { Stat } from "@/components/ui/stat";
import { Button } from "@/components/ui/button";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";

type Report = {
  start: string; end: string;
  money: { disputed: number; recovered: number; stock_gaps_open: number; stock_gaps_explained: number; spend: number };
  orders: { sent: number; automatic: number; approved: number; denied: number; emergency: number };
  suppliers: { supplier: string; deliveries: number; complete_on_time: number; disputes: number; score: number }[];
  ai: { runs: number; tokens: number };
};

export default function ReportPage() {
  const { data, error, loading } = useApi<Report>("/v1/reports/weekly");
  const act = useAction();
  const [sent, setSent] = useState(false);
  return (
    <>
      <PageHeader
        title="Weekly report"
        description={data ? `${day(data.start)} to ${day(data.end)} · emailed to the owner every Monday at 07:00` : "Emailed to the owner every Monday at 07:00"}
        actions={<Button size="sm" variant="secondary" disabled={act.busy} onClick={async () => { if (await act.run(() => api("/v1/reports/weekly/send", { method: "POST" }), "Report emailed")) setSent(true); }}>
          <Mail className="size-3.5" /> {sent ? "Sent" : "Email it to me now"}</Button>}
      />
      <div className="space-y-4">
        <ErrorNote message={error?.message ?? act.error} />
        {loading || !data ? <Card><LoadingRows /></Card> : (
          <>
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat label="Disputed with suppliers" value={etb(data.money.disputed)} hint="Overcharges found on invoices" icon={FileWarning} />
              <Stat label="Recovered" value={etb(data.money.recovered)} hint="Credits suppliers issued" icon={BadgeCheck} />
              <Stat label="Unexplained stock gaps" value={etb(data.money.stock_gaps_open)} hint={`Explained: ${etb(data.money.stock_gaps_explained)}`} icon={CircleDollarSign} />
              <Stat label="Orders sent" value={String(data.orders.sent)} hint={`${data.orders.automatic} automatic · ${data.orders.approved} approved by you · ${etb(data.money.spend)}`} icon={ShoppingCart} />
            </div>
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <CardHeader title="Supplier reliability" description="Deliveries that arrived complete and on time" />
                {data.suppliers.length === 0 ? <p className="px-5 py-4 text-sm text-slate-500">No deliveries this week.</p> : (
                  <Table>
                    <THead><tr><Th>Supplier</Th><Th className="text-right">Deliveries</Th><Th className="text-right">Complete and on time</Th><Th className="text-right">Invoice disputes</Th></tr></THead>
                    <tbody>
                      {data.suppliers.map((s) => (
                        <tr key={s.supplier}>
                          <Td className="font-medium">{s.supplier}</Td>
                          <Td className="text-right tabular-nums">{s.deliveries}</Td>
                          <Td className={`text-right tabular-nums ${s.score < 80 ? "text-red-700" : ""}`}>{s.complete_on_time} ({s.score}%)</Td>
                          <Td className="text-right tabular-nums">{s.disputes}</Td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                )}
              </Card>
              <Card>
                <CardHeader title="This week" />
                <ul className="space-y-2 px-5 py-4 text-sm">
                  <li className="flex justify-between"><span>Emergency orders</span><strong>{data.orders.emergency}</strong></li>
                  <li className="flex justify-between"><span>Orders you denied</span><strong>{data.orders.denied}</strong></li>
                  <li className="flex justify-between"><span>Agent runs</span><strong>{data.ai.runs}</strong></li>
                  <li className="flex justify-between"><span>AI tokens used</span><strong>{data.ai.tokens.toLocaleString()}</strong></li>
                </ul>
              </Card>
            </div>
          </>
        )}
      </div>
    </>
  );
}
