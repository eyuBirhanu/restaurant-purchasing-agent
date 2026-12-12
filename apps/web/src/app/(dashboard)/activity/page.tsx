"use client";

import { useState } from "react";
import { Activity as ActivityIcon, Mail, Send } from "lucide-react";
import { api } from "@/lib/api";
import { useAction, useApi } from "@/lib/use-api";
import { dateTime, label } from "@/lib/format";
import type { Activity, Run } from "@/lib/types";
import { useMe } from "@/components/auth";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardHeader } from "@/components/ui/card";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";

type Email = { id: string; kind: string; to: string; subject: string; body: string; status: string; sent_at: string | null; error: string | null; created_at: string };
const TRIGGER: Record<string, string> = { chat: "Chat", morning_check: "Morning planning", delivery_followup: "Late-delivery check" };

export default function ActivityPage() {
  const { user } = useMe();
  const [tab, setTab] = useState<"feed" | "runs" | "emails">("feed");
  const feed = useApi<{ activity: Activity[] }>("/v1/activity");
  const runs = useApi<{ runs: Run[]; tokens_24h: number }>("/v1/agent/runs");
  const emails = useApi<{ emails: Email[] }>("/v1/emails");
  const act = useAction();

  async function sendReminder(id: string) {
    if (await act.run(() => api(`/v1/emails/${id}/send`, { method: "POST" }), "Email sent")) { emails.reload(); feed.reload(); }
  }

  return (
    <>
      <PageHeader title="Activity" description="Everything the agent did, why, who allowed it and what the AI cost." />
      <div className="mb-3 flex gap-1.5" id="emails">
        {([["feed", "What happened"], ["runs", "Agent runs & AI cost"], ["emails", "Emails"]] as const).map(([t, text]) => (
          <button key={t} onClick={() => setTab(t)} className={cn("rounded-full px-3 py-1 text-xs font-medium ring-1", tab === t ? "bg-brand-600 text-white ring-brand-600" : "bg-white text-slate-600 ring-slate-200")}>{text}</button>
        ))}
      </div>
      <ErrorNote message={act.error} />

      {tab === "feed" && (
        <Card>
          {feed.loading ? <LoadingRows rows={8} /> : !feed.data?.activity.length ? (
            <EmptyState icon={ActivityIcon} title="Nothing yet" description="Actions appear here as they happen." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {feed.data.activity.map((a) => (
                <li key={a.id} className="flex items-start gap-3 px-5 py-3">
                  <Badge tone={a.actor === "agent" ? "info" : a.actor === "manager" ? "ok" : "neutral"}>{a.actor}</Badge>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm">{a.summary}</p>
                    <p className="mt-0.5 text-xs text-slate-400">{dateTime(a.created_at)} · {label(a.action)}</p>
                  </div>
                  {a.status !== "ok" && <StatusBadge status={a.status} />}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === "runs" && (
        <Card>
          <CardHeader title="Agent runs" description={runs.data ? `${runs.data.tokens_24h.toLocaleString()} AI tokens in the last 24 hours` : undefined} />
          {runs.loading ? <LoadingRows /> : !runs.data?.runs.length ? (
            <EmptyState icon={ActivityIcon} title="No runs yet" description="Scheduled runs and chats appear here with every step." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {runs.data.runs.map((r) => (
                <li key={r.id} className="px-5 py-3">
                  <details>
                    <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 text-sm">
                      <span><strong>{TRIGGER[r.trigger] ?? r.trigger}</strong>{r.input ? `: "${r.input}"` : ""}</span>
                      <span className="flex items-center gap-2 text-xs text-slate-500">
                        <StatusBadge status={r.status} /> {r.input_tokens + r.output_tokens} tokens · {(r.duration_ms / 1000).toFixed(1)} s · {dateTime(r.created_at)}
                      </span>
                    </summary>
                    {r.reply && <p className="mt-2 rounded bg-slate-50 px-3 py-2 text-sm">{r.reply}</p>}
                    <ol className="mt-2 space-y-1 text-xs text-slate-600">
                      {r.steps.map((s, i) => (
                        <li key={i} className="flex flex-wrap gap-x-2">
                          <span className="text-slate-400">{s.step}.</span>
                          <span className="font-medium">{label(s.name)}</span>
                          {s.args && <code className="text-slate-500">{JSON.stringify(s.args)}</code>}
                          {s.result && <span>{s.result}</span>}
                          {(s.model || s.tool) && <span className="text-slate-400">· {s.model ?? s.tool}{s.tokens ? ` · ${s.tokens} tokens` : ""}</span>}
                        </li>
                      ))}
                    </ol>
                    {r.error && <p className="mt-2 text-xs text-red-700">{r.error}</p>}
                  </details>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {tab === "emails" && (
        <Card>
          {emails.loading ? <LoadingRows /> : !emails.data?.emails.length ? (
            <EmptyState icon={Mail} title="No emails yet" description="Orders, summaries, reminders and credit requests appear here." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {emails.data.emails.map((e) => (
                <li key={e.id} className="px-5 py-3">
                  <details>
                    <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 text-sm">
                      <span><Badge>{label(e.kind)}</Badge> <strong className="ml-1">{e.subject}</strong> <span className="text-xs text-slate-500">to {e.to}</span></span>
                      <span className="flex items-center gap-2 text-xs text-slate-500"><StatusBadge status={e.status} /> {dateTime(e.sent_at ?? e.created_at)}</span>
                    </summary>
                    <pre className="mt-2 whitespace-pre-wrap rounded bg-slate-50 p-3 text-xs">{e.body}</pre>
                    {e.error && <p className="mt-1 text-xs text-red-700">{e.error}</p>}
                  </details>
                  {e.kind === "reminder" && e.status !== "sent" && user.role === "manager" && (
                    <Button size="sm" className="mt-2" disabled={act.busy} onClick={() => sendReminder(e.id)}><Send className="size-3.5" /> Approve and send reminder</Button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </>
  );
}
