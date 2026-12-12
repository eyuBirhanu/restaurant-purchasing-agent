"use client";

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { Mail, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, etb } from "@/lib/format";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";

type Policies = { single_order_limit: number; daily_spend_limit: number; max_price_rise_pct: number; auto_send_enabled: boolean;
  holiday_uplift_pct: number; rain_uplift_pct: number; target_food_cost_pct: number; cash_budget: number | null; suppliers: { id: string; name: string; approved: boolean }[] };
type Grant = { id: string; mode: string; active: boolean; granted_by: string; created_at: string; expires_at: string | null;
  used_at: string | null; max_amount: number | null; supplier: string | null; order_number: number | null };
type Google = { connected: boolean; email: string | null; connected_at: string | null; last_error: string | null };

function describe(g: Grant) {
  switch (g.mode) {
    case "once": return `Allow once: order #${g.order_number}`;
    case "task": return "Allow for one morning run";
    case "window": return `Allow ${g.supplier ?? "all suppliers"} until ${dateTime(g.expires_at)}`;
    case "always": return `Always allow ${g.supplier} up to ${etb(g.max_amount)}`;
    default: return `Denied: order #${g.order_number}`;
  }
}

export function SettingsView() {
  const params = useSearchParams();
  const policies = useApi<Policies>("/v1/policies");
  const grants = useApi<{ grants: Grant[] }>("/v1/grants");
  const google = useApi<Google>("/v1/google/status");
  const act = useAction();
  const [edited, setForm] = useState<Policies | null>(null);
  const [saved, setSaved] = useState(false);
  const form = edited ?? policies.data;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!form) return;
    const { suppliers: _ignored, ...body } = form;
    void _ignored;
    if (await act.run(() => api("/v1/policies", { method: "PUT", json: body }), "Rules saved")) setSaved(true);
  }
  async function toggleSupplier(id: string, approved: boolean) {
    if (await act.run(() => api(`/v1/suppliers/${id}/approved`, { method: "PUT", json: { approved } }), approved ? "Supplier approved" : "Supplier removed from the approved list")) policies.reload();
  }
  async function revoke(id: string) {
    if (await act.run(() => api(`/v1/grants/${id}`, { method: "DELETE" }), "Permission revoked")) grants.reload();
  }
  async function connect() {
    const r = await act.run(() => api<{ url: string }>("/v1/google/connect"));
    if (r) window.location.href = r.url;
  }
  async function disconnect() {
    if (await act.run(() => api("/v1/google/disconnect", { method: "POST" }), "Google disconnected")) google.reload();
  }

  const num = (key: keyof Policies) => ({
    value: form ? String(form[key]) : "",
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => { setSaved(false); setForm({ ...form!, [key]: Number(e.target.value) }); },
  });

  return (
    <>
      <PageHeader title="Rules & settings" subtitle="The limits the agent works within" description="Inside your rules the agent acts alone. Outside them it stops, asks and says why." />
      <div className="space-y-4">
        {params.get("google") === "connected" && <div className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-800">Google connected. The agent can now email suppliers and add deliveries to your calendar.</div>}
        {params.get("google") === "failed" && <ErrorNote message="Google connection failed. Please try again and allow all requested permissions." />}
        <ErrorNote message={act.error} />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Spending rules" description="Checked in the backend before every order is sent" />
            {!form ? <LoadingRows /> : (
              <form onSubmit={save} className="space-y-3 px-5 py-4 text-sm">
                <label className="flex items-center justify-between gap-3">Ask me before any order above ETB
                  <input type="number" min={1} {...num("single_order_limit")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <label className="flex items-center justify-between gap-3">Ask me if today&apos;s spending passes ETB
                  <input type="number" min={1} {...num("daily_spend_limit")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <label className="flex items-center justify-between gap-3">Ask me if a price rises by more than (%)
                  <input type="number" min={0} step="0.5" {...num("max_price_rise_pct")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <label className="flex items-center justify-between gap-3">
                  <span>Cash available for purchases today (ETB)<span className="block text-xs text-slate-500">Leave empty for no limit. If orders cost more, the agent keeps what runs out first.</span></span>
                  <input type="number" min={0} placeholder="No limit" value={form.cash_budget ?? ""}
                    onChange={(e) => { setSaved(false); setForm({ ...form, cash_budget: e.target.value === "" ? null : Number(e.target.value) }); }}
                    className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <label className="flex items-center justify-between gap-3">Send orders within the rules automatically
                  <input type="checkbox" checked={form.auto_send_enabled} onChange={(e) => { setSaved(false); setForm({ ...form, auto_send_enabled: e.target.checked }); }} className="size-4" /></label>
                <label className="flex items-center justify-between gap-3">Warn me when a dish&apos;s food cost passes (% of price)
                  <input type="number" min={1} max={100} {...num("target_food_cost_pct")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <p className="pt-2 text-xs font-medium text-slate-500">Forecast assumptions</p>
                <label className="flex items-center justify-between gap-3">Extra demand on public holidays (%)
                  <input type="number" {...num("holiday_uplift_pct")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <label className="flex items-center justify-between gap-3">Change in demand when rain is likely (%)
                  <input type="number" {...num("rain_uplift_pct")} className="h-9 w-32 rounded-md border border-slate-300 px-2 text-right" /></label>
                <div className="flex items-center gap-3 pt-1">
                  <Button type="submit" disabled={act.busy}>Save rules</Button>
                  {saved && <span className="text-xs text-green-700">Saved</span>}
                </div>
              </form>
            )}
          </Card>
          <div className="space-y-4">
            <Card>
              <CardHeader title="Approved suppliers" description="Orders to other suppliers always ask you" />
              <ul className="divide-y divide-slate-100">
                {policies.data?.suppliers.map((s) => (
                  <li key={s.id} className="flex items-center justify-between px-5 py-2.5 text-sm">
                    {s.name}
                    <input type="checkbox" checked={s.approved} onChange={(e) => toggleSupplier(s.id, e.target.checked)} aria-label={`${s.name} approved`} className="size-4" />
                  </li>
                ))}
              </ul>
            </Card>
            <Card>
              <CardHeader title="Google (Gmail + Calendar)" description="Used to email suppliers and you, and to add deliveries to the calendar" />
              <CardBody className="space-y-2 text-sm">
                {google.loading ? <LoadingRows rows={1} /> : google.data?.connected ? (
                  <>
                    <p className="flex items-center gap-2"><Mail className="size-4 text-green-600" /> Connected as <strong>{google.data.email}</strong></p>
                    <p className="text-xs text-slate-500">Since {dateTime(google.data.connected_at)}. In Google&apos;s testing mode access lasts 7 days; reconnect if sending fails.</p>
                    {google.data.last_error && <ErrorNote message={google.data.last_error} />}
                    <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={connect}>Reconnect</Button><Button size="sm" variant="ghost" onClick={disconnect}>Disconnect</Button></div>
                  </>
                ) : (
                  <>
                    <p className="text-slate-600">Not connected. Orders within your rules are approved but can&apos;t be emailed until you connect.</p>
                    <Button size="sm" onClick={connect}>Connect Google</Button>
                  </>
                )}
              </CardBody>
            </Card>
          </div>
        </div>
        <Card>
          <CardHeader title="Permissions you gave" description="Each is stored with its scope, expiry and who gave it. Revoke any time." />
          {grants.loading ? <LoadingRows /> : !grants.data?.grants.length ? (
            <p className="px-5 py-4 text-sm text-slate-500">No permissions yet. They appear when you approve a held order.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {grants.data.grants.map((g) => (
                <li key={g.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-2.5 text-sm">
                  <span className="flex items-center gap-2"><ShieldCheck className="size-4 text-slate-400" /> {describe(g)}</span>
                  <span className="flex items-center gap-2 text-xs text-slate-500">
                    {g.granted_by} · {dateTime(g.created_at)}
                    <Badge tone={g.active ? "ok" : "neutral"}>{g.active ? "active" : g.used_at ? "used" : "inactive"}</Badge>
                    {g.active && g.mode !== "deny" && <Button size="sm" variant="ghost" onClick={() => revoke(g.id)}>Revoke</Button>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
