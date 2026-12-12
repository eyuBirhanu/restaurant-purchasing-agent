"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, Bot, Check, CircleAlert, History, Maximize2, MessageSquare, Minimize2, Plus, Trash2, X } from "lucide-react";
import { api, apiStream, ApiRequestError } from "@/lib/api";
import { notifyDataChanged } from "@/lib/use-api";
import { OPEN_AGENT } from "@/lib/events";
import { stepProgress, stepText } from "@/lib/steps";
import { dateTime } from "@/lib/format";
import type { AgentAction, ChatResult, Conversation, Run } from "@/lib/types";
import { cn } from "@/lib/cn";
import { Spinner } from "@/components/ui/feedback";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "@/components/ui/toast";
import { useMe } from "@/components/auth";

type Msg = { role: "user" | "agent"; text: string; run?: Run; actions?: AgentAction[] };
type LiveStep = { name: string; args: Record<string, unknown>; done: boolean; ok?: boolean };

const MANAGER_EXAMPLES = ["What needs my decision?", "Why are we ordering chicken?", "Set the price rise limit to 10%", "Order 10 kg tomatoes"];
const STAFF_EXAMPLES = ["Green Valley came, only 4 kg tomatoes", "Chicken count is 25 kg", "2 kg tomatoes spoiled"];

/** The app's screens; a link anywhere else (a page the model made up) is shown as plain text. */
const SCREENS = new Set(["", "orders", "plan", "stock", "invoices", "suppliers", "sales", "margins", "report", "activity", "settings"]);
const isScreen = (href: string) => SCREENS.has(href.split(/[/?#]/)[1] ?? "");

/** Plain text with **bold** and [links](/path) to app screens. */
function RichText({ text, onNavigate }: { text: string; onNavigate: () => void }) {
  // A link wrapped in bold is just a link; a link to "/orders/2" (a number, not an id) is plain text.
  const clean = text.replace(/\*\*(\[[^\]]+\]\([^)]+\))\*\*/g, "$1").replace(/\[([^\]]+)\]\((?!\/|https?:)[^)]*\)/g, "$1").replace(/\[([^\]]+)\]\(\/[a-z-]+\/\d{1,6}\)/g, "$1");
  const parts = clean.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\(\/[^)\s]*\))/g);
  return (
    <p className="whitespace-pre-wrap leading-relaxed">
      {parts.map((part, i) => {
        const link = part.match(/^\[([^\]]+)\]\((\/[^)\s]*)\)$/);
        if (link && !isScreen(link[2])) return <Fragment key={i}>{link[1]}</Fragment>;
        if (link) return <Link key={i} href={link[2]} onClick={onNavigate} className="font-medium text-brand-700 underline">{link[1]}</Link>;
        if (part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
        return <Fragment key={i}>{part}</Fragment>;
      })}
    </p>
  );
}

function ActionCard({ action, canConfirm, onChange, onNavigate, onSettled }: {
  action: AgentAction; canConfirm: boolean; onChange: (a: AgentAction) => void; onNavigate: () => void; onSettled: () => void;
}) {
  const [busy, setBusy] = useState(false);
  async function decide(what: "confirm" | "cancel") {
    setBusy(true);
    try {
      const a = await api<AgentAction>(`/v1/agent/actions/${action.id}/${what}`, { method: "POST" });
      onChange(a);
      if (a.status === "done") { notifyDataChanged(); toast(a.result ?? "Done."); }
      if (a.status === "failed") toast(a.result ?? "Not done.", "error");
    } catch (e) {
      toast(e instanceof ApiRequestError ? e.message : "Something went wrong.", "error");
    } finally {
      setBusy(false);
      onSettled(); // reload every card's real status from the server
    }
  }
  const state = {
    pending: { box: "border-amber-200 bg-amber-50/70", label: "Needs your confirmation", tone: "text-amber-800" },
    done: { box: "border-emerald-200 bg-emerald-50/70", label: "Done", tone: "text-emerald-800" },
    failed: { box: "border-red-200 bg-red-50/70", label: "Not done", tone: "text-red-800" },
    cancelled: { box: "border-slate-200 bg-slate-50", label: "Cancelled", tone: "text-slate-500" },
  }[action.status];
  return (
    <div className={cn("mt-2 rounded-lg border p-3 text-sm text-slate-800", state.box)}>
      <p className={cn("text-[11px] font-semibold uppercase tracking-wide", state.tone)}>{state.label}</p>
      <p className="mt-0.5 font-medium">{action.title}</p>
      {action.details.length > 0 && (
        <ul className="mt-1 space-y-0.5 text-xs text-slate-600">{action.details.map((d, i) => <li key={i}>· {d}</li>)}</ul>
      )}
      {action.result && <p className={cn("mt-2 text-xs", state.tone)}>{action.result}</p>}
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {action.status === "pending" && canConfirm && (
          <>
            <button disabled={busy} onClick={() => decide("confirm")} className="inline-flex h-7 items-center gap-1 rounded-md bg-brand-600 px-3 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-50">
              {busy ? <Spinner /> : <Check className="size-3.5" aria-hidden />} Confirm
            </button>
            <button disabled={busy} onClick={() => decide("cancel")} className="h-7 rounded-md bg-white px-3 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-50">Cancel</button>
          </>
        )}
        {action.status === "pending" && !canConfirm && <span className="text-xs text-slate-600">A manager needs to confirm this.</span>}
        {action.status === "done" && action.link && <Link href={action.link} onClick={onNavigate} className="text-xs font-medium text-brand-700 hover:underline">Open →</Link>}
      </div>
    </div>
  );
}

function Steps({ run, showCost }: { run: Run; showCost: boolean }) {
  const steps = run.steps.filter((s) => s.name !== "reply");
  if (!steps.length) return null;
  return (
    <details className="group mt-2 text-xs text-slate-500">
      <summary className="cursor-pointer list-none select-none hover:text-slate-700">
        <span className="group-open:hidden">Show what I did ({steps.length})</span><span className="hidden group-open:inline">Hide steps</span>
      </summary>
      <ol className="mt-1.5 space-y-1 border-l border-slate-200 pl-3">
        {steps.map((s, i) => (
          <li key={i} className="flex items-center gap-1.5">
            {s.ok === false ? <CircleAlert className="size-3 text-amber-600" aria-hidden /> : <Check className="size-3 text-emerald-600" aria-hidden />}
            {s.ok === false ? `Couldn't: ${stepText(s).toLowerCase()}` : stepText(s)}
          </li>
        ))}
      </ol>
      {showCost && <p className="mt-1 text-[11px] text-slate-400">{(run.input_tokens + run.output_tokens).toLocaleString()} AI tokens · {(run.duration_ms / 1000).toFixed(1)} s</p>}
    </details>
  );
}

export function ChatPanel() {
  const me = useMe();
  const isManager = me.user.role === "manager";
  const convKey = `rpa.chat.conversation.${me.user.id}`;
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(() => typeof window !== "undefined" && localStorage.getItem("rpa.chat.expanded") === "1");
  const [showHistory, setShowHistory] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(() => (typeof window === "undefined" ? null : sessionStorage.getItem(convKey)));
  const [messages, setMessages] = useState<Msg[]>([]);
  const [loadingConv, setLoadingConv] = useState(false);
  const [history, setHistory] = useState<Conversation[] | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [live, setLive] = useState<LiveStep[]>([]);
  const [draft, setDraft] = useState("");
  const pathname = usePathname();
  const end = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { localStorage.setItem("rpa.chat.expanded", expanded ? "1" : "0"); }, [expanded]);
  useEffect(() => {
    if (conversationId) sessionStorage.setItem(convKey, conversationId);
    else sessionStorage.removeItem(convKey);
  }, [conversationId, convKey]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, live, open]);
  // Esc closes the chat (unless a drawer or picture on top handles it first).
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented) setOpen(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const loadConversation = useCallback(async (id: string) => {
    setLoadingConv(true);
    try {
      const c = await api<{ messages: Msg[] }>(`/v1/agent/conversations/${id}`);
      setMessages(c.messages);
      setConversationId(id);
    } catch {
      setConversationId(null);
      setMessages([]);
    } finally {
      setLoadingConv(false);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    try { setHistory((await api<{ conversations: Conversation[] }>("/v1/agent/conversations")).conversations); } catch { setHistory([]); }
  }, []);

  // Restore the open conversation the first time the panel opens.
  const restored = useRef(false);
  useEffect(() => {
    if (open && !restored.current) {
      restored.current = true;
      if (conversationId) void loadConversation(conversationId);
    }
    if (open && (showHistory || expanded)) void loadHistory();
  }, [open, showHistory, expanded, conversationId, loadConversation, loadHistory]);

  const send = useCallback(async (text: string) => {
    if (!text.trim() || busy) return;
    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    if (box.current) box.current.style.height = "auto";
    setBusy(true);
    setLive([]);
    setDraft("");
    try {
      let result: ChatResult | null = null;
      await apiStream("/v1/agent/chat/stream", { message: text, conversation_id: conversationId, page: pathname }, (e) => {
        if (e.type === "delta") setDraft((d) => d + String(e.text));
        if (e.type === "step") {
          setDraft(""); // words before a tool call were a preamble; the real answer follows
          setLive((s) => [...s, { name: String(e.name), args: (e.args as Record<string, unknown>) ?? {}, done: false }]);
        }
        if (e.type === "step_done") setLive((s) => {
          const i = s.findIndex((x) => x.name === e.name && !x.done);
          return i < 0 ? s : s.map((x, j) => (j === i ? { ...x, done: true, ok: Boolean(e.ok) } : x));
        });
        if (e.type === "done") result = e.result as ChatResult;
        if (e.type === "error") throw new ApiRequestError(500, "agent_error", String(e.message));
      });
      const r = result as ChatResult | null;
      if (!r) throw new ApiRequestError(500, "agent_error", "No answer came back. Please try again.");
      setConversationId(r.conversation_id);
      setMessages((m) => [...m, { role: "agent", text: r.reply ?? "Done.", run: r, actions: r.actions }]);
      if (r.changed) notifyDataChanged();
      void loadHistory();
    } catch (e) {
      setMessages((m) => [...m, { role: "agent", text: e instanceof Error ? e.message : "Something went wrong." }]);
    } finally {
      setBusy(false);
      setLive([]);
      setDraft("");
      box.current?.focus();
    }
  }, [busy, conversationId, loadHistory, pathname]);

  // Other parts of the app (top bar, search) can open the agent, optionally with a question.
  useEffect(() => {
    const onOpen = (e: Event) => {
      setOpen(true);
      const msg = (e as CustomEvent).detail?.message as string | undefined;
      if (msg) setTimeout(() => void send(msg), 0);
    };
    window.addEventListener(OPEN_AGENT, onOpen);
    return () => window.removeEventListener(OPEN_AGENT, onOpen);
  }, [send]);

  function newChat() { setConversationId(null); setMessages([]); setShowHistory(false); box.current?.focus(); }
  async function removeConversation(id: string) {
    await api(`/v1/agent/conversations/${id}`, { method: "DELETE" }).catch(() => null);
    if (id === conversationId) newChat();
    void loadHistory();
  }
  function updateAction(msgIndex: number, a: AgentAction) {
    setMessages((all) => all.map((m, i) => (i !== msgIndex ? m : { ...m, actions: m.actions?.map((x) => (x.id === a.id ? a : x)) })));
  }
  const refreshCards = useCallback(() => {
    if (!conversationId) return;
    api<{ messages: Msg[] }>(`/v1/agent/conversations/${conversationId}`).then((c) => setMessages(c.messages)).catch(() => null);
  }, [conversationId]);
  const close = () => setOpen(false);
  const examples = isManager ? MANAGER_EXAMPLES : STAFF_EXAMPLES;

  const historyList = (
    <div className="flex h-full flex-col">
      <button onClick={newChat} className="m-3 flex h-8 items-center justify-center gap-1.5 rounded-md text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50">
        <Plus className="size-4" aria-hidden /> New chat
      </button>
      <p className="px-4 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Recent</p>
      <ul className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
        {history === null && Array.from({ length: 4 }).map((_, i) => <li key={i} className="px-2 py-1.5"><Skeleton className="h-4 w-full" /></li>)}
        {history?.length === 0 && <li className="px-2 py-1.5 text-xs text-slate-400">No conversations yet.</li>}
        {history?.map((c) => (
          <li key={c.id} className="group flex min-w-0 items-center">
            <button onClick={() => { void loadConversation(c.id); setShowHistory(false); }}
              className={cn("min-w-0 flex-1 rounded-md px-2 py-1.5 text-left text-sm hover:bg-slate-100", c.id === conversationId && "bg-slate-100 font-medium")}>
              <span className="block truncate">{c.title}</span>
              <span className="block text-[11px] text-slate-400">{dateTime(c.updated_at)}</span>
            </button>
            <button onClick={() => removeConversation(c.id)} className="invisible rounded p-1 text-slate-400 hover:text-red-700 group-hover:visible" aria-label={`Delete ${c.title}`}>
              <Trash2 className="size-3.5" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );

  return (
    <>
      <button onClick={() => setOpen(true)} className={cn("fixed bottom-20 right-4 z-30 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-3 text-sm font-medium text-white shadow-lg hover:bg-brand-700 lg:bottom-6 lg:right-6", open && "hidden")}>
        <MessageSquare className="size-4" aria-hidden /> Ask the agent
      </button>
      {open && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/20" onClick={close}>
          <section onClick={(e) => e.stopPropagation()} aria-label="Agent"
            className={cn("flex h-full w-full flex-col border-l border-slate-200 bg-white shadow-2xl transition-[max-width]", expanded ? "max-w-4xl" : "max-w-md")}>
            <header className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-slate-200 px-3">
              <div className="flex min-w-0 items-center gap-2">
                {!expanded && (
                  <button onClick={() => setShowHistory((h) => !h)} className={cn("rounded-md p-1.5 text-slate-500 hover:bg-slate-100", showHistory && "bg-slate-100 text-slate-800")} aria-label="Conversations" title="Conversations">
                    <History className="size-4" />
                  </button>
                )}
                <span className="flex size-6 items-center justify-center rounded-md bg-brand-600 text-white"><Bot className="size-3.5" aria-hidden /></span>
                <span className="truncate text-sm font-semibold">{history?.find((c) => c.id === conversationId)?.title ?? "Purchasing agent"}</span>
              </div>
              <div className="flex items-center">
                <button onClick={newChat} className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100" aria-label="New chat" title="New chat"><Plus className="size-4" /></button>
                <button onClick={() => setExpanded((x) => !x)} className="hidden rounded-md p-1.5 text-slate-500 hover:bg-slate-100 sm:block" aria-label={expanded ? "Smaller" : "Expand"} title={expanded ? "Smaller" : "Expand"}>
                  {expanded ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}
                </button>
                <button onClick={close} className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100" aria-label="Close"><X className="size-4" /></button>
              </div>
            </header>
            <div className="flex min-h-0 flex-1">
              {expanded && <aside className="hidden w-60 shrink-0 border-r border-slate-200 bg-slate-50/60 sm:block">{historyList}</aside>}
              {!expanded && showHistory ? (
                <div className="min-w-0 flex-1 overflow-hidden">{historyList}</div>
              ) : (
                <div className="flex min-w-0 flex-1 flex-col">
                  <div className="flex-1 overflow-y-auto" aria-live="polite">
                    <div className={cn("mx-auto space-y-4 p-4", expanded && "max-w-2xl py-6")}>
                      {loadingConv && <div className="space-y-3"><Skeleton className="ml-auto h-8 w-2/3" /><Skeleton className="h-16 w-4/5" /></div>}
                      {!loadingConv && messages.length === 0 && (
                        <div className="py-8 text-center">
                          <span className="mx-auto flex size-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700"><Bot className="size-5" aria-hidden /></span>
                          <p className="mt-3 text-sm font-semibold">How can I help?</p>
                          <p className="mx-auto mt-1 max-w-xs text-xs text-slate-500">Ask about stock, orders and invoices, or tell me what to do. Anything important waits for your Confirm.</p>
                          <div className="mt-4 flex flex-wrap justify-center gap-1.5">
                            {examples.map((e) => (
                              <button key={e} onClick={() => send(e)} disabled={busy} className="rounded-full px-3 py-1.5 text-xs text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-50">{e}</button>
                            ))}
                          </div>
                        </div>
                      )}
                      {messages.map((m, i) => (
                        m.role === "user" ? (
                          <div key={i} className="flex justify-end">
                            <div className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-3.5 py-2 text-sm text-white">{m.text}</div>
                          </div>
                        ) : (
                          <div key={i} className="flex gap-2.5">
                            <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-700"><Bot className="size-3.5" aria-hidden /></span>
                            <div className="min-w-0 flex-1 text-sm text-slate-800">
                              <RichText text={m.text} onNavigate={close} />
                              {m.actions?.map((a) => (
                                <ActionCard key={a.id} action={a} canConfirm={isManager || !a.manager_only} onChange={(x) => updateAction(i, x)} onNavigate={close} onSettled={refreshCards} />
                              ))}
                              {m.run && <Steps run={m.run} showCost={isManager} />}
                            </div>
                          </div>
                        )
                      ))}
                      {busy && (
                        <div className="flex gap-2.5">
                          <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-700"><Bot className="size-3.5" aria-hidden /></span>
                          <ol className="min-w-0 flex-1 space-y-1 text-sm text-slate-600">
                            {live.map((s, i) => (
                              <li key={i} className="flex items-center gap-2">
                                {!s.done ? <Spinner /> : s.ok === false ? <CircleAlert className="size-4 text-amber-600" aria-hidden /> : <Check className="size-4 text-emerald-600" aria-hidden />}
                                <span className={cn(s.done && "text-slate-500")}>{!s.done ? stepProgress(s.name, s.args) : s.ok === false ? `Couldn't: ${stepText(s).toLowerCase()}` : stepText(s)}</span>
                              </li>
                            ))}
                            {!draft && (live.length === 0 || live.every((s) => s.done)) && (
                              <li className="flex items-center gap-2 text-slate-500"><Spinner /> {live.length ? "Writing the answer…" : "Thinking…"}</li>
                            )}
                            {draft && <li className="text-slate-800"><RichText text={draft} onNavigate={close} /><span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse bg-brand-600 align-text-bottom" aria-hidden /></li>}
                          </ol>
                        </div>
                      )}
                      <div ref={end} />
                    </div>
                  </div>
                  <div className="shrink-0 border-t border-slate-200 p-3">
                    <form onSubmit={(e) => { e.preventDefault(); void send(input); }}
                      className={cn("mx-auto flex items-end gap-2 rounded-xl border border-slate-300 bg-white p-1.5 pl-3 focus-within:border-brand-600", expanded && "max-w-2xl")}>
                      <textarea ref={box} value={input} rows={1} maxLength={2000} placeholder="Ask or tell the agent…" aria-label="Message"
                        onChange={(e) => {
                          setInput(e.target.value);
                          e.target.style.height = "auto";
                          e.target.style.height = `${Math.min(e.target.scrollHeight, 128)}px`;
                        }}
                        onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(input); } }}
                        className="max-h-32 min-h-8 flex-1 resize-none overflow-y-auto bg-transparent py-1.5 text-sm outline-none [scrollbar-width:none]" />
                      <button disabled={busy || !input.trim()} className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-white disabled:opacity-40" aria-label="Send">
                        <ArrowUp className="size-4" />
                      </button>
                    </form>
                    <p className={cn("mx-auto mt-1.5 text-center text-[11px] text-slate-400", expanded && "max-w-2xl")}>Counts and waste are saved at once. Orders, emails and rule changes wait for your Confirm.</p>
                  </div>
                </div>
              )}
            </div>
          </section>
        </div>
      )}
    </>
  );
}
