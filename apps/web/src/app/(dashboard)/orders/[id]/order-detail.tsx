"use client";

import Link from "next/link";
import { Fragment, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { AlertTriangle, ArrowLeft, Calculator, Camera, CheckCircle2, PackageCheck, Pencil, Send } from "lucide-react";
import { api } from "@/lib/api";
import { preparePhoto } from "@/lib/upload";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, day, etb, qty } from "@/lib/format";
import type { Invoice, Order } from "@/lib/types";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorNote, LoadingRows, Spinner } from "@/components/ui/feedback";
import { Table, Td, Th, THead } from "@/components/ui/table";
import { CalculationView } from "@/components/calculation";
import { DecisionPanel, type DecisionBody } from "@/components/decision-panel";
import { SupplierUpdateCard, SupplierUpdateImpact } from "@/components/supplier-update";
import { Badge } from "@/components/ui/badge";
import { Drawer } from "@/components/ui/drawer";

/** "Stock will run short before the next delivery: Chicken 40.000 kg." → the sentence only;
 *  the items are in the table right below. */
function shortReason(reason: string) {
  const first = reason.split(":")[0].trim();
  return first.endsWith(".") ? first : `${first}.`;
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 truncate text-sm font-medium text-slate-900">{children}</dd>
    </div>
  );
}

export function OrderDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useMe();
  const isManager = user.role === "manager";
  const { data: order, error, loading, setData } = useApi<Order>(`/v1/orders/${id}`);
  const decision = useAction();
  const receipt = useAction();
  const upload = useAction();
  const edit = useAction();
  const notice = useAction();
  const [open, setOpen] = useState<string | null>(null);
  const [received, setReceived] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState<{ line: string; value: string } | null>(null);

  if (loading) return <Card><LoadingRows rows={6} /></Card>;
  if (!order) return <ErrorNote message={error?.message ?? "Order not found."} />;
  const lines = order.lines ?? [];
  const editable = isManager && ["draft", "awaiting_approval", "approved"].includes(order.status);

  async function decide(body: DecisionBody) {
    const r = await decision.run(() => api<{ order: Order; sent: number[] }>(`/v1/orders/${id}/decision`, { method: "POST", json: body }),
      (x) => x.order.status === "rejected" ? `Order #${x.order.number} denied` : x.order.status === "sent" ? `Order #${x.order.number} approved and emailed to ${x.order.supplier.name}` : `Order #${x.order.number} approved`);
    if (r) setData(r.order);
  }
  async function retry() {
    const r = await decision.run(() => api<{ order: Order }>(`/v1/orders/${id}/retry-send`, { method: "POST" }), (x) => x.order.status === "sent" ? "Order emailed" : "Tried again");
    if (r) setData(r.order);
  }
  async function saveEdit() {
    if (!editing) return;
    const r = await edit.run(() => api<Order>(`/v1/orders/${id}/lines`, { method: "PATCH", json: { line_id: editing.line, quantity: Number(editing.value) } }), "Quantity saved");
    if (r) { setData(r); setEditing(null); }
  }
  async function confirmReceipt(e: React.FormEvent) {
    e.preventDefault();
    const body = Object.fromEntries(lines.map((l) => [l.id, Number(received[l.id] ?? l.quantity)]));
    const r = await receipt.run(() => api<Order>(`/v1/orders/${id}/receipt`, { method: "POST", json: { lines: body } }), "Delivery recorded; stock updated");
    if (r) setData(r);
  }
  async function sendNotice() {
    if (!order?.shortage_notice) return;
    const ok = await notice.run(() => api(`/v1/emails/${order.shortage_notice!.id}/send`, { method: "POST" }), `Note sent to ${order.supplier.name}`);
    if (ok) setData(await api<Order>(`/v1/orders/${id}`));
  }
  async function uploadInvoice(file: File) {
    const r = await upload.run(async () => {
      const form = new FormData();
      form.append("file", await preparePhoto(file));
      return api<{ invoice: Invoice; duplicate: boolean }>(`/v1/orders/${id}/invoice`, { method: "POST", body: form });
    });
    if (r) router.push(`/invoices/${r.invoice.id}${r.duplicate ? "?duplicate=1" : ""}`);
  }

  return (
    <>
      <Link href="/orders" className="mb-3 inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"><ArrowLeft className="size-3" /> Orders</Link>
      <PageHeader
        title={`Order #${order.number} · ${order.supplier.name}`}
        actions={<>{order.is_emergency && <Badge tone="danger">emergency</Badge>}<StatusBadge status={order.status} /></>}
      />
      <div className="space-y-4">
        <Card>
          <dl className="grid grid-cols-2 gap-4 px-5 py-4 sm:grid-cols-4">
            <Fact label="Total">{etb(order.total)}</Fact>
            <Fact label="Items">{lines.length}</Fact>
            <Fact label="Ordered">{day(order.order_date)}</Fact>
            <Fact label="Expected delivery">{day(order.expected_delivery)}</Fact>
          </dl>
          {order.reason && <p className="border-t border-slate-100 px-5 py-3 text-sm text-slate-600"><span className="font-medium text-slate-800">Why: </span>{shortReason(order.reason)}</p>}
        </Card>
        {order.last_error && (
          <div className="space-y-2"><ErrorNote message={order.last_error} />
            {isManager && order.status === "approved" && <Button size="sm" variant="secondary" onClick={retry} disabled={decision.busy}>Retry sending</Button>}
          </div>
        )}

        {isManager && order.status === "awaiting_approval" && (
          <Card><CardHeader title="Your decision" description="The backend checks this permission before anything is sent. Opening this page approves nothing." />
            <CardBody><DecisionPanel order={order} busy={decision.busy} error={decision.error} onDecide={decide} /></CardBody>
          </Card>
        )}

        <Card>
          <CardHeader title="Items" description="Click an item to see how the amount was worked out" />
          <Table>
            <THead><tr><Th>Item</Th><Th className="text-right">Ordered</Th><Th className="text-right">Price</Th><Th className="text-right">Line total</Th><Th className="text-right">Received</Th><Th className="w-8" /></tr></THead>
            <tbody>
              {lines.map((l) => (
                <Fragment key={l.id}>
                  <tr className="cursor-pointer hover:bg-slate-50" onClick={() => setOpen(l.id)}>
                    <Td className="font-medium">{l.item}</Td>
                    <Td className="text-right tabular-nums" onClick={(e) => editable && e.stopPropagation()}>
                      {editing?.line === l.id ? (
                        <span className="inline-flex items-center gap-1">
                          <input type="number" min={0} step="any" value={editing.value} onChange={(e) => setEditing({ line: l.id, value: e.target.value })} className="h-7 w-20 rounded border border-slate-300 px-1 text-right" />
                          <Button size="sm" onClick={saveEdit} disabled={edit.busy}>Save</Button>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1">{qty(l.quantity, l.unit)}
                          {editable && <button aria-label="Edit quantity" onClick={() => setEditing({ line: l.id, value: String(l.quantity) })}><Pencil className="size-3 text-slate-400" /></button>}
                        </span>
                      )}
                    </Td>
                    <Td className="text-right tabular-nums">{etb(l.unit_price, 2)}</Td>
                    <Td className="text-right tabular-nums">{etb(l.quantity * l.unit_price)}</Td>
                    <Td className="text-right tabular-nums">{l.received_quantity === null ? (l.confirmed_quantity !== null ? <span className="text-xs text-amber-700">{qty(l.confirmed_quantity, l.unit)} on time{l.backorder_date ? `, rest ${day(l.backorder_date)}` : ""}</span> : "-") : (
                      <span className={l.received_quantity < l.quantity ? "font-medium text-red-700" : ""}>{qty(l.received_quantity, l.unit)}</span>)}</Td>
                    <Td><Calculator className="size-4 text-slate-400" aria-label="How this amount was worked out" /></Td>
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </Table>
          {edit.error && <div className="p-3"><ErrorNote message={edit.error} /></div>}
          {editable && <p className="px-5 py-2 text-xs text-slate-500">Editing a quantity cancels any earlier approval; the order is checked again.</p>}
        </Card>

        {order.supplier_updates.length > 0 && (
          <Card>
            <CardHeader title="Supplier updates" description="What changed and what it means for stock" />
            <CardBody className="space-y-3">
              {order.supplier_updates.map((u, i) => <SupplierUpdateImpact key={i} u={u} />)}
            </CardBody>
          </Card>
        )}
        {isManager && order.status === "sent" && <SupplierUpdateCard order={order} onDone={setData} />}

        {["sent", "partly_received"].includes(order.status) && !order.receipt && (
          <Card>
            <CardHeader title="Confirm delivery" description="Enter what actually arrived. The invoice is checked against this." />
            <form onSubmit={confirmReceipt} className="space-y-3 px-5 py-4">
              {lines.map((l) => (
                <label key={l.id} className="flex items-center justify-between gap-3 text-sm">
                  <span>{l.item} <span className="text-xs text-slate-500">(ordered {qty(l.quantity, l.unit)})</span></span>
                  <span className="flex items-center gap-1">
                    <input type="number" inputMode="decimal" min={0} step="any" defaultValue={l.quantity}
                      onChange={(e) => setReceived((r) => ({ ...r, [l.id]: e.target.value }))}
                      className="h-10 w-24 rounded-md border border-slate-300 px-2 text-right" />
                    <span className="w-10 text-xs text-slate-500">{l.unit}</span>
                  </span>
                </label>
              ))}
              <ErrorNote message={receipt.error} />
              <Button type="submit" disabled={receipt.busy}><PackageCheck className="size-4" /> Confirm received</Button>
            </form>
          </Card>
        )}

        {!!order.shortage?.length && (
          <Card>
            <CardHeader title="Short delivery"
              description={order.shortage_notice?.status === "sent" ? `${order.supplier.name} was told ${dateTime(order.shortage_notice.sent_at)}` : order.shortage_notice?.status === "withdrawn" ? order.shortage_notice.detail ?? "Covered by a credit request" : "Tell the supplier, so they deliver the rest or invoice only what arrived"}
              action={order.shortage_notice?.status === "sent" ? <Badge tone="ok">supplier told</Badge> : order.shortage_notice?.status === "withdrawn" ? <Badge tone="ok">settled by credit</Badge> : <Badge tone="warn">not told yet</Badge>} />
            <ul className="divide-y divide-slate-100 text-sm">
              {order.shortage.map((x) => (
                <li key={x.item} className="flex items-center justify-between gap-3 px-5 py-2.5">
                  <span><span className="font-medium">{x.item}</span> <span className="text-slate-500">{qty(x.received, x.unit)} of {qty(x.ordered, x.unit)} arrived</span></span>
                  <span className="tabular-nums text-slate-700">{qty(x.missing, x.unit)} missing · {etb(x.value)}</span>
                </li>
              ))}
            </ul>
            {isManager && order.shortage_notice && ["draft", "failed"].includes(order.shortage_notice.status) && (
              <div className="border-t border-slate-100 px-5 py-3">
                <Button size="sm" disabled={notice.busy} onClick={sendNotice}><Send className="size-3.5" /> Send the note to {order.supplier.name}</Button>
                <ErrorNote message={notice.error} />
              </div>
            )}
          </Card>
        )}

        {order.receipt && (
          <Card>
            <CardHeader title="Delivery and invoice" description={`Received ${day(order.receipt.received_on)} by ${order.receipt.received_by}${order.receipt.note ? ` · ${order.receipt.note}` : ""}`} />
            <CardBody className="space-y-3">
              {order.invoice_id ? (
                <Link href={`/invoices/${order.invoice_id}`} className="text-sm font-medium text-brand-700 hover:underline">Open the invoice check →</Link>
              ) : isManager ? (
                <>
                  <p className="text-sm text-slate-600">Photograph the supplier&apos;s invoice. The agent reads it and compares it with this order and what was received.</p>
                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-md bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700">
                    {upload.busy ? <Spinner /> : <Camera className="size-4" />} {upload.busy ? "Reading the invoice…" : "Upload invoice photo"}
                    <input type="file" accept="image/png,image/jpeg,image/webp" capture="environment" className="sr-only" disabled={upload.busy}
                      onChange={(e) => e.target.files?.[0] && uploadInvoice(e.target.files[0])} />
                  </label>
                  <p className="text-xs text-slate-500">No invoice handy? <a className="underline" href="/demo/invoice-merkato-INV-2041.png" download>Download the demo invoice</a> for order #1.</p>
                  <ErrorNote message={upload.error} />
                </>
              ) : <p className="text-sm text-slate-500">The manager checks the invoice.</p>}
            </CardBody>
          </Card>
        )}

        {order.policy?.checks && order.policy.checks.length > 0 && (() => {
          const failed = order.policy.checks.filter((c) => !c.ok);
          const passed = order.policy.checks.filter((c) => c.ok);
          return (
            <Card>
              <CardHeader title="Rule check" description={failed.length ? `${failed.length === 1 ? "1 rule" : `${failed.length} rules`} held this order · ${passed.length} passed` : `All ${passed.length} rules passed`} />
              <ul className="divide-y divide-slate-100 text-sm">
                {failed.map((c) => (
                  <li key={c.code + c.detail} className="flex items-start gap-2 px-5 py-2.5 text-slate-800">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-500" aria-hidden />{c.detail}
                  </li>
                ))}
              </ul>
              {passed.length > 0 && (
                <details className="border-t border-slate-100 px-5 py-2.5 text-sm">
                  <summary className="cursor-pointer select-none text-slate-500 hover:text-slate-800">Show the {passed.length === 1 ? "rule" : `${passed.length} rules`} that passed</summary>
                  <ul className="mt-2 space-y-1.5">
                    {passed.map((c) => <li key={c.code + c.detail} className="flex items-start gap-2 text-slate-600"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" aria-hidden />{c.detail}</li>)}
                  </ul>
                </details>
              )}
            </Card>
          );
        })()}
        <p className="text-xs text-slate-400">Created {dateTime(order.created_at)}{order.sent_at && ` · emailed ${dateTime(order.sent_at)}`} · version {order.version}</p>
      </div>
      {(() => {
        const l = lines.find((x) => x.id === open);
        return (
          <Drawer open={!!l} onClose={() => setOpen(null)} title={l ? `${l.item}: why ${qty(l.quantity, l.unit)}` : ""} subtitle={`Order #${order.number} · ${order.supplier.name}`}>
            {l && <CalculationView calc={l.calculation} unit={l.unit} />}
          </Drawer>
        );
      })()}
    </>
  );
}
