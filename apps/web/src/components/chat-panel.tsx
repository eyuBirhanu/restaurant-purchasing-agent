"use client";

import { useEffect, useRef, useState } from "react";
import { Bot, MessageSquare, Send, X } from "lucide-react";
import { api } from "@/lib/api";
import type { Run } from "@/lib/types";
import { cn } from "@/lib/cn";
import { Spinner } from "@/components/ui/feedback";

type Msg = { role: "user" | "agent"; text: string; run?: Run };

const EXAMPLES = ["Why are we ordering chicken?", "2 kg tomatoes spoiled", "What needs my decision?"];

export function ChatPanel() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Msg[]>([
    { role: "agent", text: "Hi! Ask me about stock, orders or invoices, or tell me about waste (\"2 kg tomatoes spoiled\")." },
  ]);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => end.current?.scrollIntoView({ behavior: "smooth" }), [messages, open]);

  async function send(text: string) {
    if (!text.trim() || busy) return;
    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    setBusy(true);
    try {
      const run = await api<Run>("/v1/agent/chat", { method: "POST", json: { message: text } });
      setMessages((m) => [...m, { role: "agent", text: run.reply ?? "Done.", run }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "agent", text: e instanceof Error ? e.message : "Something went wrong." }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className={cn("fixed bottom-20 right-4 z-30 flex items-center gap-2 rounded-full bg-brand-600 px-4 py-3 text-sm font-medium text-white shadow-lg hover:bg-brand-700 lg:bottom-6 lg:right-6", open && "hidden")}
      >
        <MessageSquare className="size-4" aria-hidden /> Ask the agent
      </button>
      {open && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-900/20 lg:bg-transparent" onClick={() => setOpen(false)}>
          <section
            className="flex h-full w-full max-w-md flex-col border-l border-slate-200 bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
            aria-label="Ask the agent"
          >
            <header className="flex h-14 items-center justify-between border-b border-slate-200 px-4">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <Bot className="size-4 text-brand-600" aria-hidden /> Ask the agent
              </div>
              <button onClick={() => setOpen(false)} className="rounded p-1.5 hover:bg-slate-100" aria-label="Close">
                <X className="size-4" />
              </button>
            </header>
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {messages.map((m, i) => (
                <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                  <div className={cn("max-w-[85%] rounded-lg px-3 py-2 text-sm", m.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800")}>
                    <p className="whitespace-pre-wrap">
                      {m.text.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
                        part.startsWith("**") && part.endsWith("**") ? <strong key={j}>{part.slice(2, -2)}</strong> : part)}
                    </p>
                    {m.run && m.run.steps.length > 0 && (
                      <details className="mt-2 text-xs text-slate-500">
                        <summary className="cursor-pointer">
                          {m.run.steps.filter((s) => s.name !== "reply").length} tool step(s) ·{" "}
                          {m.run.input_tokens + m.run.output_tokens} tokens · {(m.run.duration_ms / 1000).toFixed(1)} s
                        </summary>
                        <ol className="mt-1 list-decimal space-y-0.5 pl-4">
                          {m.run.steps.map((s, j) => (
                            <li key={j}>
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
                {EXAMPLES.map((e) => (
                  <button key={e} onClick={() => send(e)} className="rounded-full border border-slate-200 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50">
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
              <p className="mt-2 text-[11px] text-slate-400">The agent can read data and record stock notes. It can&apos;t send, approve or spend.</p>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
