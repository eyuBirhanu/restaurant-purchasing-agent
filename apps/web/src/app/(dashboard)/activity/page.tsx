"use client";

import { useState } from "react";
import { Activity as ActivityIcon, Bot, Mail, Send } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, label } from "@/lib/format";
import { stepText } from "@/lib/steps";
import type { Activity, Run } from "@/lib/types";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DataTable, type Column } from "@/components/ui/data-table";
import { ErrorNote } from "@/components/ui/feedback";
import { FilterChips } from "@/components/ui/filter-chips";

type Email = { id: string; kind: string; to: string; subject: string; body: string; status: string; sent_at: string | null; error: string | null; created_at: string };
const TRIGGER: Record<string, string> = { chat: "Chat", morning_check: "Morning planning", delivery_followup: "Late-delivery check" };
const ACTOR: Record<string, "info" | "ok" | "neutral"> = { agent: "info", manager: "ok" };

const FEED: Column<Activity>[] = [
  { id: "when", header: "When", sort: (a) => a.created_at, className: "w-40 whitespace-nowrap", cell: (a) => <span className="text-xs text-slate-500">{dateTime(a.created_at)}</span> },
  { id: "who", header: "Who", sort: (a) => a.actor, className: "w-24", cell: (a) => <Badge tone={ACTOR[a.actor] ?? "neutral"}>{a.actor}</Badge> },
  { id: "what", header: "What happened", cell: (a) => <span>{a.summary} {a.status !== "ok" && <StatusBadge status={a.status} />}</span> },
  { id: "type", header: "Type", hide: "md", sort: (a) => a.action, cell: (a) => <span className="text-xs text-slate-500">{label(a.action)}</span> },
];

const RUNS: Column<Run>[] = [
  { id: "when", header: "When", sort: (r) => r.created_at, className: "w-40 whitespace-nowrap", cell: (r) => <span className="text-xs text-slate-500">{dateTime(r.created_at)}</span> },
  { id: "what", header: "Run", cell: (r) => <span><strong className="font-medium">{TRIGGER[r.trigger] ?? r.trigger}</strong>{r.input ? <span className="text-slate-500">: {r.input.slice(0, 80)}</span> : null}</span> },
  { id: "status", header: "Status", sort: (r) => r.status, cell: (r) => <StatusBadge status={r.status} /> },
  { id: "tokens", header: "AI tokens", align: "right", hide: "sm", sort: (r) => r.input_tokens + r.output_tokens, cell: (r) => (r.input_tokens + r.output_tokens).toLocaleString() },
  { id: "time", header: "Time", align: "right", hide: "md", sort: (r) => r.duration_ms, cell: (r) => `${(r.duration_ms / 1000).toFixed(1)} s` },
];

function RunDetail({ r }: { r: Run }) {
  return (
    <div className="space-y-2 text-sm">
      {r.reply && <p className="rounded-md bg-white px-3 py-2 ring-1 ring-slate-200">{r.reply}</p>}
      <ol className="space-y-1">
        {r.steps.map((s, i) => (
          <li key={i} className="flex flex-wrap items-baseline gap-x-2 text-xs">
            <span className="w-4 text-slate-400">{i + 1}.</span>
            <span className={s.ok === false ? "text-red-700" : "text-slate-700"}>{stepText(s)}</span>
            {s.model && <span className="text-slate-400">{s.model}{s.tokens ? ` · ${s.tokens} tokens` : ""}</span>}
          </li>
        ))}
      </ol>
      {r.error && <p className="text-xs text-red-700">{r.error}</p>}
    </div>
  );
}

export default function ActivityPage() {
  const { user } = useMe();
  const [tab, setTab] = useState("feed");
  const feed = useApi<{ activity: Activity[] }>("/v1/activity?limit=200");
  const runs = useApi<{ runs: Run[]; tokens_24h: number }>("/v1/agent/runs");
  const isManager = user?.role === "manager";
  const emails = useApi<{ emails: Email[] }>(isManager ? "/v1/emails" : null);
  const act = useAction();

  async function sendReminder(id: string) {
    if (await act.run(() => api(`/v1/emails/${id}/send`, { method: "POST" }), "Email sent")) { emails.reload(); feed.reload(); }
  }

  async function checked(id: string, wasSent: boolean) {
    if (await act.run(() => api(`/v1/emails/${id}/resolve`, { method: "POST", json: { was_sent: wasSent } }), "Saved")) { emails.reload(); feed.reload(); }
  }

  const EMAILS: Column<Email>[] = [
    { id: "when", header: "When", sort: (e) => e.sent_at ?? e.created_at, className: "w-40 whitespace-nowrap", cell: (e) => <span className="text-xs text-slate-500">{dateTime(e.sent_at ?? e.created_at)}</span> },
    { id: "kind", header: "Type", sort: (e) => e.kind, cell: (e) => <Badge>{label(e.kind)}</Badge> },
    { id: "subject", header: "Subject", cell: (e) => <span className="font-medium">{e.subject}</span> },
    { id: "to", header: "To", hide: "md", cell: (e) => <span className="text-xs text-slate-500">{e.to}</span> },
    { id: "status", header: "Status", sort: (e) => e.status, cell: (e) => <StatusBadge status={e.status} /> },
  ];

  const tabs = isManager
    ? ([["feed", "What happened"], ["runs", "Agent runs"], ["emails", "Emails"]] as const)
    : ([["feed", "What happened"], ["runs", "Agent runs"]] as const);
  return (
    <>
      <PageHeader title="Activity" subtitle="Everything the agent did, and every email it sent" description="Everything the agent did, why, who allowed it, and what the AI cost. Nothing is hidden." />
      <ErrorNote message={act.error} />
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3" id="emails">
          <FilterChips options={tabs} value={tab} onChange={setTab} />
          {tab === "runs" && runs.data && <span className="text-xs text-slate-500"><Bot className="mr-1 inline size-3.5" />{runs.data.tokens_24h.toLocaleString()} AI tokens in the last 24 hours</span>}
        </div>
        {tab === "feed" && (
          <DataTable rows={feed.data?.activity} loading={feed.loading} columns={FEED} rowId={(a) => a.id} pageSize={15}
            searchText={(a) => `${a.summary} ${a.actor} ${a.action}`} searchPlaceholder="Search activity"
            empty={{ icon: ActivityIcon, title: "Nothing yet", description: "Actions appear here as they happen." }} />
        )}
        {tab === "runs" && (
          <DataTable rows={runs.data?.runs} loading={runs.loading} columns={RUNS} rowId={(r) => r.id} pageSize={15}
            searchText={(r) => `${TRIGGER[r.trigger] ?? r.trigger} ${r.input ?? ""} ${r.reply ?? ""}`} searchPlaceholder="Search runs"
            expand={(r) => <RunDetail r={r} />}
            empty={{ icon: Bot, title: "No runs yet", description: "Scheduled runs and chats appear here with every step." }} />
        )}
        {tab === "emails" && (
          <DataTable rows={emails.data?.emails} loading={emails.loading} columns={EMAILS} rowId={(e) => e.id} pageSize={15}
            searchText={(e) => `${e.subject} ${e.to} ${e.kind}`} searchPlaceholder="Search emails"
            expand={(e) => (
              <div className="space-y-2">
                <p className="text-xs text-slate-500">To {e.to}</p>
                <EmailPreview id={e.id} />
                {e.error && <p className="text-xs text-red-700">{e.error}</p>}
                {e.status === "sending" && user.role === "manager" && (
                  <div className="space-y-2">
                    <p className="text-xs text-slate-600">Sending didn&apos;t finish. Is this email in Gmail&apos;s Sent folder?</p>
                    <div className="flex gap-2">
                      <Button size="sm" disabled={act.busy} onClick={() => checked(e.id, true)}>Yes, it was sent</Button>
                      <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => checked(e.id, false)}>No, it wasn&apos;t</Button>
                    </div>
                  </div>
                )}
                {["reminder", "shortage"].includes(e.kind) && ["draft", "failed"].includes(e.status) && user.role === "manager" && (
                  <Button size="sm" disabled={act.busy} onClick={() => sendReminder(e.id)}><Send className="size-3.5" /> Approve and send</Button>
                )}
              </div>
            )}
            empty={{ icon: Mail, title: "No emails yet", description: "Orders, summaries, reminders and credit requests appear here." }} />
        )}
      </Card>
    </>
  );
}


/** The email exactly as it was sent, in a sandboxed frame (no scripts, links open nothing here). */
function EmailPreview({ id }: { id: string }) {
  const { data, loading } = useApi<{ html: string }>(`/v1/emails/${id}/html`);
  if (loading || !data) return <div className="h-64 animate-pulse rounded-md bg-slate-100" />;
  return <iframe title="Email as sent" sandbox="" srcDoc={data.html} className="h-[28rem] w-full rounded-md bg-white ring-1 ring-slate-200" />;
}
