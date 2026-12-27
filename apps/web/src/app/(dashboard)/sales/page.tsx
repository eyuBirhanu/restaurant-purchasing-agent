"use client";

import { useState } from "react";
import { FileUp, Receipt } from "lucide-react";
import { api } from "@/lib/api";
import { checkSize } from "@/lib/upload";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, etb, qty } from "@/lib/format";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ErrorNote, LoadingRows, Spinner } from "@/components/ui/feedback";
import { DataTable } from "@/components/ui/data-table";

type Import = { id: string; filename: string; rows_total: number; rows_new: number; rows_duplicate: number;
  rows_rejected: number; errors: string[]; created_at: string };
type Dish = { name: string; code: string; price: number; recipe: { item: string; unit: string; quantity: number }[] };

export default function SalesPage() {
  const imports = useApi<{ imports: Import[] }>("/v1/sales/imports");
  const menu = useApi<{ menu: Dish[] }>("/v1/menu");
  const act = useAction();
  const [last, setLast] = useState<Import | null>(null);

  async function upload(file: File) {
    const r = await act.run(async () => {
      const form = new FormData();
      form.append("file", checkSize(file));
      return api<Import>("/v1/sales/import", { method: "POST", body: form });
    });
    if (r) { setLast(r); imports.reload(); }
  }

  return (
    <>
      <PageHeader title="Sales import" subtitle="Upload sales so stock goes down with every dish sold" description="Upload the day's sales export from the POS at closing. Recipes turn sales into ingredients used. Importing the same file twice changes nothing: every sale has a unique ID." />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Upload sales file" description="CSV columns: sale_id, date, item_code, quantity" />
          <CardBody className="space-y-3">
            <label className="flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-600 hover:border-brand-600 hover:bg-brand-50/40">
              {act.busy ? <Spinner /> : <FileUp className="size-6 text-slate-400" />}
              {act.busy ? "Importing…" : "Choose the POS export (.csv)"}
              <input type="file" accept=".csv,text/csv" className="sr-only" disabled={act.busy}
                onChange={(e) => { if (e.target.files?.[0]) upload(e.target.files[0]); e.target.value = ""; }} />
            </label>
            <a href="/demo/sales-today.csv" download className="block text-xs text-brand-700 underline">Download today&apos;s demo sales file</a>
            <ErrorNote message={act.error} />
            {last && (
              <div className="rounded-md bg-green-50 p-3 text-sm text-green-800">
                Imported <strong>{last.rows_new}</strong> new sales{last.rows_duplicate > 0 && <>, skipped <strong>{last.rows_duplicate}</strong> already imported</>}
                {last.rows_rejected > 0 && <>, rejected <strong>{last.rows_rejected}</strong></>}. Stock updated.
                {last.errors.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-amber-800">{last.errors.map((e) => <li key={e}>{e}</li>)}</ul>}
              </div>
            )}
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Import history" />
          <DataTable rows={imports.data?.imports} loading={imports.loading} rowId={(i) => i.id} initialSort={{ id: "when", desc: true }}
            empty={{ icon: Receipt, title: "No imports yet", description: "The demo restaurant already has 4 weeks of sales history." }}
            columns={[
              { id: "file", header: "File", sort: (i) => i.filename, cell: (i) => <span className="font-medium">{i.filename}</span> },
              { id: "when", header: "When", sort: (i) => i.created_at, cell: (i) => <span className="text-slate-500">{dateTime(i.created_at)}</span> },
              { id: "new", header: "New", align: "right", sort: (i) => i.rows_new, cell: (i) => i.rows_new },
              { id: "dup", header: "Duplicates", align: "right", hide: "sm", sort: (i) => i.rows_duplicate, cell: (i) => (i.rows_duplicate ? <Badge tone="info">{i.rows_duplicate} skipped</Badge> : 0) },
              { id: "rej", header: "Rejected", align: "right", hide: "sm", sort: (i) => i.rows_rejected, cell: (i) => (i.rows_rejected ? <Badge tone="warn">{i.rows_rejected}</Badge> : 0) },
            ]} />
        </Card>
      </div>
      <Card className="mt-4">
        <CardHeader title="Menu and recipes" description="Ingredients used per portion" />
        {menu.loading ? <LoadingRows rows={3} /> : (
          <div className="grid gap-px bg-slate-100 sm:grid-cols-2 lg:grid-cols-3">
            {menu.data?.menu.map((d) => (
              <div key={d.code} className="bg-white px-5 py-4">
                <p className="text-sm font-medium">{d.name} <span className="text-xs text-slate-400">{d.code} · {etb(d.price)}</span></p>
                <ul className="mt-2 space-y-0.5 text-xs text-slate-600">
                  {d.recipe.map((r) => <li key={r.item} className="flex justify-between"><span>{r.item}</span><span className="tabular-nums">{qty(r.quantity, r.unit)}</span></li>)}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Card>
    </>
  );
}
