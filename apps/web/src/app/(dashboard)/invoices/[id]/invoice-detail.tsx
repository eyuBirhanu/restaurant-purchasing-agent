"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { useParams, useSearchParams } from "next/navigation";
import { AlertTriangle, ArrowLeft, BadgeCheck, CheckCircle2, Maximize2, Send, ZoomIn, ZoomOut, X } from "lucide-react";
import { api, apiBlobUrl } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, etb, qty } from "@/lib/format";
import type { Invoice } from "@/lib/types";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";

export function InvoiceDetail() {
  const { id } = useParams<{ id: string }>();
  const duplicate = useSearchParams().get("duplicate") === "1";
  const { user } = useMe();
  const { data: inv, error, loading, setData } = useApi<Invoice>(`/v1/invoices/${id}`);
  const [image, setImage] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ subject: string; body: string } | null>(null);
  const send = useAction();
  const [zoom, setZoom] = useState<number | null>(null);

  useEffect(() => { apiBlobUrl(`/v1/invoices/${id}/image`).then(setImage).catch(() => setImage(null)); }, [id]);

  if (loading) return <Card><LoadingRows rows={8} /></Card>;
  if (!inv) return <ErrorNote message={error?.message ?? "Invoice not found."} />;
  const credit = inv.credit;
  const subject = draft?.subject ?? credit?.subject ?? "";
  const body = draft?.body ?? credit?.body ?? "";
  const setSubject = (v: string) => setDraft({ subject: v, body });
  const setBody = (v: string) => setDraft({ subject, body: v });
  const isManager = user.role === "manager";

  async function approveAndSend() {
    const r = await send.run(async () => {
      if (credit && (subject !== credit.subject || body !== credit.body)) {
        await api(`/v1/invoices/${id}/credit`, { method: "PATCH", json: { subject, body } });
      }
      return api<Invoice>(`/v1/invoices/${id}/credit/send`, { method: "POST" });
    }, "Credit request emailed to the supplier");
    if (r) { setData(r); setDraft(null); }
  }
  async function markCredited() {
    const r = await send.run(() => api<Invoice>(`/v1/invoices/${id}/credit/received`, { method: "POST" }), "Marked as credited: money recovered");
    if (r) setData(r);
  }

  return (
    <>
      <Link href="/invoices" className="mb-3 inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"><ArrowLeft className="size-3" /> Invoices</Link>
      <PageHeader
        title={`Invoice ${inv.invoice_number} · ${inv.supplier}`}
        subtitle={`Billed ${etb(inv.invoice_total)} · checked against ${inv.order ? `order #${inv.order.number}` : "the order"} and what arrived`}
        actions={<StatusBadge status={credit?.status === "credited" ? "credited" : inv.status} />}
      />
      <div className="space-y-4">
        {duplicate && <div className="rounded-md border border-brand-100 bg-brand-50 px-3 py-2 text-sm text-brand-800">This invoice was already checked, so the second upload was ignored. No second dispute was created.</div>}
        {inv.disputed_total > 0 && (credit?.status === "credited" ? (
          <div className="flex items-center gap-4 rounded-lg border border-emerald-200 bg-emerald-50 p-4">
            <CheckCircle2 className="size-8 shrink-0 text-emerald-600" aria-hidden />
            <div>
              <p className="text-sm text-emerald-800">Recovered from {inv.supplier}</p>
              <p className="text-2xl font-semibold tracking-tight text-emerald-900 tabular-nums">{etb(inv.disputed_total)}</p>
              <p className="text-xs text-emerald-700">The supplier issued a credit for the overbilling below.</p>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
            <AlertTriangle className="size-8 shrink-0 text-amber-500" aria-hidden />
            <div>
              <p className="text-sm text-amber-900">Overbilled: {inv.findings?.filter((f) => f.amount > 0).length} line(s) don&apos;t match</p>
              <p className="text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{etb(inv.disputed_total)}</p>
              <p className="text-xs text-amber-800">{credit?.status === "sent" ? "Credit requested; waiting for the supplier." : "Disputed until the supplier issues a credit."}</p>
            </div>
          </div>
        ))}
        <div className="grid gap-4 xl:grid-cols-5">
          <Card className="xl:col-span-2">
            <CardHeader title="Invoice photo" description={inv.ai ? `Read by ${inv.ai.model} · ${inv.ai.input_tokens + inv.ai.output_tokens} tokens · ${(inv.ai.ms / 1000).toFixed(1)} s` : undefined} />
            <CardBody>
              {image ? (
                <button onClick={() => setZoom(1)} className="group relative mx-auto block w-full max-w-md cursor-zoom-in" aria-label="Open the invoice photo full size">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={image} alt={`Invoice ${inv.invoice_number}`} className="w-full rounded border border-slate-200" />
                  <span className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-md bg-slate-900/70 px-2 py-1 text-xs text-white opacity-80 group-hover:opacity-100"><Maximize2 className="size-3" /> Full size</span>
                </button>
              ) : <div className="h-80 animate-pulse rounded bg-slate-100" />}
            </CardBody>
          </Card>
          <Card className="order-first xl:order-none xl:col-span-3">
            <CardHeader title="Three-way match" description="Ordered (with agreed prices) vs received vs billed. Calculated in code, not by the AI." />
            <Table>
              <THead><tr><Th>Item</Th><Th className="text-right">Ordered</Th><Th className="text-right">Received</Th><Th className="text-right">Billed</Th><Th className="text-right">Agreed</Th><Th className="text-right">Billed price</Th></tr></THead>
              <tbody>
                {inv.findings?.map((f) => (
                  <tr key={f.item}>
                    <Td className="min-w-40 font-medium">{f.item}
                      {f.problems.map((p) => <p key={p} className="text-xs font-normal text-slate-500">{p}</p>)}
                    </Td>
                    <Td className="whitespace-nowrap text-right tabular-nums">{qty(f.ordered, f.unit)}</Td>
                    <Td className={`text-right tabular-nums ${f.received < f.billed ? "font-semibold text-red-700" : ""}`}>{qty(f.received, f.unit)}</Td>
                    <Td className="whitespace-nowrap text-right tabular-nums">{qty(f.billed, f.unit)}</Td>
                    <Td className="text-right tabular-nums">{etb(f.agreed_price)}</Td>
                    <Td className={`text-right tabular-nums ${f.billed_price > f.agreed_price ? "font-semibold text-red-700" : ""}`}>{etb(f.billed_price)}</Td>
                  </tr>
                ))}
                <tr><Td colSpan={5} className="text-right font-medium">{credit?.status === "credited" ? "Recovered" : "Total disputed"}</Td><Td className={`text-right font-semibold tabular-nums ${credit?.status === "credited" ? "text-emerald-700" : "text-slate-900"}`}>{etb(inv.disputed_total)}</Td></tr>
              </tbody>
            </Table>
            {!!inv.review_notes?.length && (
              <div className="border-t border-slate-100 px-5 py-3">
                <p className="text-xs font-medium text-amber-800">Needs a person to review</p>
                <ul className="mt-1 list-disc pl-5 text-xs text-amber-800">{inv.review_notes.map((n) => <li key={n}>{n}</li>)}</ul>
              </div>
            )}
          </Card>
        </div>

        {credit && (
          <Card>
            <CardHeader title="Credit request to the supplier" description={credit.status === "draft" ? "Drafted by the agent. Edit if needed; it's sent only when you approve." : `Sent ${dateTime(credit.sent_at)}`} action={<StatusBadge status={credit.status} />} />
            <CardBody className="space-y-3">
              <input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={credit.status !== "draft" || !isManager}
                className="h-9 w-full rounded-md border border-slate-300 px-3 text-sm disabled:bg-slate-50" aria-label="Subject" />
              <textarea value={body} onChange={(e) => setBody(e.target.value)} disabled={credit.status !== "draft" || !isManager} rows={12}
                className="w-full rounded-md border border-slate-300 p-3 font-mono text-xs disabled:bg-slate-50" aria-label="Email" />
              <ErrorNote message={send.error} />
              {isManager && credit.status === "draft" && <Button onClick={approveAndSend} disabled={send.busy}><Send className="size-4" /> Approve and send to {inv.supplier}</Button>}
              {isManager && credit.status === "sent" && (
                <div className="flex flex-wrap items-center gap-3">
                  <Button variant="secondary" onClick={approveAndSend} disabled={send.busy}>Send again</Button>
                  <Button onClick={markCredited} disabled={send.busy}><BadgeCheck className="size-4" /> Supplier issued the credit</Button>
                </div>
              )}
            </CardBody>
          </Card>
        )}
      </div>
      {zoom !== null && image && createPortal(
        <div className="fixed inset-0 z-50 flex flex-col bg-slate-950/90 fade-in" role="dialog" aria-modal="true" aria-label="Invoice photo">
          <div className="flex items-center justify-between bg-slate-950 px-4 py-3 text-white">
            <span className="text-sm">Invoice {inv.invoice_number} · {inv.supplier}</span>
            <div className="flex items-center gap-1">
              <button onClick={() => setZoom((z) => Math.max(0.5, (z ?? 1) - 0.25))} className="rounded p-2 hover:bg-white/10" aria-label="Zoom out"><ZoomOut className="size-4" /></button>
              <span className="w-12 text-center text-xs tabular-nums">{Math.round(zoom * 100)}%</span>
              <button onClick={() => setZoom((z) => Math.min(4, (z ?? 1) + 0.25))} className="rounded p-2 hover:bg-white/10" aria-label="Zoom in"><ZoomIn className="size-4" /></button>
              <button onClick={() => setZoom(null)} className="ml-2 rounded p-2 hover:bg-white/10" aria-label="Close"><X className="size-5" /></button>
            </div>
          </div>
          <div className="flex-1 overflow-auto" onClick={(e) => { if (e.target === e.currentTarget) setZoom(null); }}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={image} alt={`Invoice ${inv.invoice_number}`} style={{ width: `${zoom * 100}%`, maxWidth: "none" }} className="mx-auto block min-w-[min(100%,48rem)] max-w-none p-4"
              onClick={() => setZoom((z) => ((z ?? 1) >= 2 ? 1 : (z ?? 1) + 0.5))} />
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}
