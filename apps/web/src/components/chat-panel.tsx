"use client";

import Link from "next/link";
import { Fragment, useEffect, useRef, useState } from "react";
import { Bot, Check, MessageSquare, Send, Trash2, X } from "lucide-react";
import { api, ApiRequestError } from "@/lib/api";
import { notifyDataChanged } from "@/lib/use-api";
import type { AgentAction, ChatResult, Run } from "@/lib/types";
import { cn } from "@/lib/cn";
import { Spinner } from "@/components/ui/feedback";
import { useMe } from "@/components/auth";
import { toast } from "@/components/ui/toast";

type Msg = { role: "user" | "agent"; text: string; run?: Run; actions?: AgentAction[] };

const STORE = "rpa.chat";
const WELCOME: Msg = {
  role: "agent",
  text: "Hi! I can answer questions and do the work with you: approve or change orders, order extra stock, record counts and waste, change rules, recipes and prices, and email suppliers. Anything important waits for your Confirm.",
};
const MANAGER_EXAMPLES = ["What needs my decision?", "Approve order 2 once", "Set the price rise limit to 10%", "Order 10 kg tomatoes"];
const STAFF_EXAMPLES = ["Chicken count is 25 kg", "2 kg tomatoes spoiled", "How much beef do we have?"];

/** Plain text with **bold** and [links](/path) to app screens. */
function RichText({ text, onNavigate }: { text: string; onNavigate: () => void }) {
  const parts = text.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\(\/[^)\s]*\))/g);
  return (
    <p className="whitespace-pre-wrap">
      {parts.map((part, i) => {
        const link = part.match(/^\[([^\]]+)\]\((\/[^)\s]*)\)$/);
        if (link) return <Link key={i} href={link[2]} onClick={onNavigate} className="font-medium text-brand-700 underline">{link[1]}</Link>;
        if (part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
        return <Fragment key={i}>{part}</Fragment>;
      })}
    </p>
  );
}

function ActionCard({ action, canConfirm, onChange, onNavigate }: {
  action: AgentAction; canConfirm: boolean; onChange: (a: AgentAction) => void; onNavigate: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function decide(what: "confirm" | "cancel") {
    setBusy(true);
    setError(null);
    try {
      const a = await api<AgentAction>(`/v1/agent/actions/${action.id}/${what}`, { method: "POST" });
      onChange(a);
      if (a.status === "done") { notifyDataChanged(); toast(a.result ?? "Done."); }
      if (a.status === "failed") toast(a.result ?? "Not done.", "error");
    } catch (e) {
      setError(e instanceof ApiRequestError ? e.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }
  const tone = { pending: "border-amber-300 bg-amber-50", done: "border-emerald-300 bg-emerald-50",
    failed: "border-red-300 bg-red-50", cancelled: "border-slate-200 bg-slate-50" }[action.status];
  return (
    <div className={cn("mt-2 rounded-lg border p-3 text-sm text-slate-800", tone)}>
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        {action.status === "pending" ? "Needs your confirmation" : action.status === "done" ? "Done" : action.status === "failed" ? "Not done" : "Cancelled"}
      </p>
      <p className="mt-0.5 font-medium">{action.title}</p>
      {action.details.length > 0 && (
        <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs text-slate-600">
          {action.details.map((d, i) => <li key={i}>{d}</li>)}
        </ul>
      )}
      {action.result && <p className={cn("mt-2 text-xs", action.status === "failed" ? "text-red-700" : "text-emerald-800")}>{action.result}</p>}
      {error && <p className="mt-2 text-xs text-red-700">{error}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {action.status === "pending" && canConfirm && (
          <>
            <button disabled={busy} onClick={() => decide("confirm")} className="inline-flex items-center gap-1 rounded-md bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-50">
              {busy ? <Spinner /> : <Check className="size-3.5" aria-hidden />} Confirm
            </button>
            <button disabled={busy} onClick={() => decide("cancel")} className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50">
              Cancel
            </button>
          </>
        )}
        {action.status === "pending" && !canConfirm && <span className="text-xs text-slate-600">A manager needs to confirm this.</span>}
        {action.link && (
          <Link href={action.link} onClick={onNavigate} className="text-xs font-medium text-brand-700 underline">Open</Link>
        )}
      </div>
    </div>
  );
}

export function ChatPanel() {
  const me = useMe();
  const isManager = me.user.role === "manager";
  const store = `${STORE}.${me.user.id}`;
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Msg[]>(() => {
    if (typeof window === "undefined") return [WELCOME];
    try {
      const saved = JSON.parse(sessionStorage.getItem(store) ?? "null");
      return Array.isArray(saved) && saved.length ? saved : [WELCOME];
    } catch {
      return [WELCOME];
    }
  });
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, open]);
  useEffect(() => {
    sessionStorage.setItem(store, JSON.stringify(messages.slice(-40)));
  }, [messages, store]);

  async function send(text: string) {
    if (!text.trim() || busy) return;
    const history = messages.slice(1).slice(-12).map((m) => ({
      role: m.role,
      text: m.text + (m.actions?.length ? `\n[Proposed: ${m.actions.map((a) => `${a.title} (${a.status})`).join("; ")}]` : ""),
    }));
    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    setBusy(true);
    try {
      const run = await api<ChatResult>("/v1/agent/chat", { method: "POST", json: { message: text, history } });
      setMessages((m) => [...m, { role: "agent", text: run.reply ?? "Done.", run, actions: run.actions }]);
      if (run.changed) notifyDataChanged();
    } catch (e) {
      setMessages((m) => [...m, { role: "agent", text: e instanceof Error ? e.message : "Something went wrong." }]);
    } finally {
      setBusy(false);
    }
  }

  function updateAction(msgIndex: number, a: AgentAction) {
    setMessages((all) => all.map((m, i) => i !== msgIndex ? m : { ...m, actions: m.actions?.map((x) => (x.id === a.id ? a : x)) }));
  }

  const close = () => setOpen(false);
  const examples = isManager ? MANAGER_EXAMPLES : STAFF_EXAMPLES;

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className={cn("fixed bottom-20 right-4 z-30 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-3 text-sm font-medium text-white shadow-lg hover:bg-brand-700 lg:bottom-6 lg:right-6", open && "hidden")}
      >
        <MessageSquare className="size-4" aria-hidden /> Ask the agent
      </button>
      {open && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/20 lg:bg-transparent" onClick={close}>
          <section
            className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
            aria-label="Ask the agent"
          >
            <header className="flex h-14 items-center justify-between border-b border-slate-200 px-4">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Bot className="size-4 text-brand-600" aria-hidden /> Ask the agent
              </div>
              <div className="flex items-center gap-1">
                <button onClick={() => setMessages([WELCOME])} className="rounded p-1.5 text-slate-500 hover:bg-slate-100" aria-label="Clear conversation" title="Clear conversation">
                  <Trash2 className="size-4" />
                </button>
                <button onClick={close} className="rounded p-1.5 hover:bg-slate-100" aria-label="Close">
                  <X className="size-4" />
                </button>
              </div>
            </header>
            <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
              {messages.map((m, i) => (
                <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                  <div className={cn("max-w-[88%] rounded-lg px-3 py-2 text-sm", m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800")}>
                    <RichText text={m.text} onNavigate={close} />
                    {m.actions?.map((a) => (
                      <ActionCard key={a.id} action={a} canConfirm={isManager || !a.manager_only} onChange={(x) => updateAction(i, x)} onNavigate={close} />
                    ))}
                    {m.run && m.run.steps.length > 0 && (
                      <details className="mt-2 text-xs text-slate-500">
                        <summary className="cursor-pointer">
                          {m.run.steps.filter((s) => s.name !== "reply").length} tool step(s) ·{" "}
                          {m.run.input_tokens + m.run.output_tokens} tokens · {(m.run.duration_ms / 1000).toFixed(1)} s
                        </summary>
                        <ol className="mt-1 list-decimal space-y-0.5 pl-4">
                          {m.run.steps.map((s, j) => (
                            <li key={j} className={cn(s.ok === false && "text-red-600")}>
                              {s.name.replaceAll("_", " ")} {s.args ? JSON.stringify(s.args) : ""} {s.model ? `· ${s.model}` : ""}
                            </li>
                          ))}
                        </ol>
                      </details>
                    )}
                  </div>
                </div>
              ))}
              {busy && <div className="flex items-center gap-2 text-xs text-slate-500"><Spinner /> Thinking…</div>}
              <div ref={end} />
            </div>
            <div className="border-t border-slate-200 p-3">
              <div className="mb-2 flex flex-wrap gap-1.5">
                {examples.map((e) => (
                  <button key={e} onClick={() => send(e)} disabled={busy} className="rounded-full border border-slate-200 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50 disabled:opacity-50">
                    {e}
                  </button>
                ))}
              </div>
              <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex gap-2">
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask or tell the agent…"
                  maxLength={2000}
                  className="h-9 flex-1 rounded-md border border-slate-300 px-3 text-sm focus:border-brand-600 focus:outline-none"
                />
                <button disabled={busy || !input.trim()} className="flex size-9 items-center justify-center rounded-md bg-brand-600 text-white disabled:opacity-50" aria-label="Send">
                  <Send className="size-4" />
                </button>
              </form>
              <p className="mt-2 text-[11px] text-slate-400">Counts and waste are recorded at once. Anything that sends, spends or changes rules waits for your Confirm, and your rules are checked again.</p>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
