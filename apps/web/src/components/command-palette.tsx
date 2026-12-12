"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { CornerDownLeft, MessageSquare, Search, type LucideIcon } from "lucide-react";
import { OPEN_SEARCH, openAgent } from "@/lib/events";
import { cn } from "@/lib/cn";
import { useMe } from "@/components/auth";
import { NAV } from "@/components/layout/nav";

type Command = { id: string; label: string; hint: string; icon: LucideIcon; run: () => void };

export function CommandPalette() {
  const router = useRouter();
  const { user } = useMe();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen((o) => !o); }
    };
    const onOpen = () => setOpen(true);
    window.addEventListener("keydown", onKey);
    window.addEventListener(OPEN_SEARCH, onOpen);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener(OPEN_SEARCH, onOpen); };
  }, []);

  const commands = useMemo<Command[]>(() => {
    const pages = NAV.filter((n) => user.role === "manager" || n.staff).map((n) => ({
      id: n.href, label: n.label, hint: "Go to page", icon: n.icon, run: () => router.push(n.href),
    }));
    const q = query.trim();
    const ask: Command[] = q ? [{ id: "ask", label: `Ask the agent: "${q}"`, hint: "Agent", icon: MessageSquare, run: () => openAgent(q) }] : [];
    const match = pages.filter((c) => c.label.toLowerCase().includes(q.toLowerCase()));
    return [...match, ...ask];
  }, [query, router, user.role]);

  function close() { setOpen(false); setQuery(""); setActive(0); }
  function choose(c: Command | undefined) { if (!c) return; close(); c.run(); }

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-900/30 p-4 pt-[12vh]" onClick={close}>
      <div role="dialog" aria-label="Search" className="w-full max-w-lg overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-slate-200 px-4">
          <Search className="size-4 text-slate-400" aria-hidden />
          <input ref={input} autoFocus value={query} placeholder="Search pages, or type a question for the agent…"
            onChange={(e) => { setQuery(e.target.value); setActive(0); }}
            onKeyDown={(e) => {
              if (e.key === "Escape") close();
              if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, commands.length - 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
              if (e.key === "Enter") { e.preventDefault(); choose(commands[active]); }
            }}
            className="h-12 flex-1 bg-transparent text-sm outline-none" aria-label="Search" />
          <kbd className="rounded border border-slate-200 px-1.5 text-[10px] text-slate-500">Esc</kbd>
        </div>
        <ul className="max-h-80 overflow-y-auto p-2" role="listbox">
          {commands.length === 0 && <li className="px-3 py-6 text-center text-sm text-slate-500">No matches.</li>}
          {commands.map((c, i) => {
            const Icon = c.icon;
            return (
              <li key={c.id} role="option" aria-selected={i === active}>
                <button onMouseEnter={() => setActive(i)} onClick={() => choose(c)}
                  className={cn("flex w-full items-center gap-3 rounded-md px-3 py-2 text-left text-sm", i === active ? "bg-brand-50 text-brand-800" : "text-slate-700")}>
                  <Icon className="size-4 shrink-0 text-slate-500" aria-hidden />
                  <span className="flex-1 truncate">{c.label}</span>
                  <span className="text-xs text-slate-400">{c.hint}</span>
                  {i === active && <CornerDownLeft className="size-3.5 text-slate-400" aria-hidden />}
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
