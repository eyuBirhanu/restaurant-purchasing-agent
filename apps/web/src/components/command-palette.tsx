"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Boxes, CornerDownLeft, FileUp, MessageSquare, Play, Receipt, Search, ShoppingCart, Truck, UtensilsCrossed, FileSearch, type LucideIcon } from "lucide-react";
import { api } from "@/lib/api";
import { notifyDataChanged } from "@/lib/use-api";
import { OPEN_SEARCH, openAgent } from "@/lib/events";
import { toast } from "@/components/ui/toast";
import { Spinner } from "@/components/ui/feedback";
import { cn } from "@/lib/cn";
import { useMe } from "@/components/auth";
import { NAV } from "@/components/layout/nav";

type Command = { id: string; label: string; hint: string; icon: LucideIcon; run: () => void; group: string };
type Result = { type: string; title: string; subtitle: string; href: string };
const ICONS: Record<string, LucideIcon> = { item: Boxes, order: ShoppingCart, supplier: Truck, invoice: FileSearch, dish: UtensilsCrossed };

export function CommandPalette() {
  const router = useRouter();
  const { user } = useMe();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const [results, setResults] = useState<Result[]>([]);
  const [searching, setSearching] = useState(false);

  // Search the restaurant's data as you type (short pause first, so we don't call on every key).
  const term = query.trim();
  const tooShort = term.length < 2 && !/^#?\d+$/.test(term);
  useEffect(() => {
    if (!open || tooShort) return;
    const timer = setTimeout(() => {
      setSearching(true);
      api<{ results: Result[] }>(`/v1/search?q=${encodeURIComponent(term)}`)
        .then((r) => setResults(r.results))
        .catch(() => setResults([]))
        .finally(() => setSearching(false));
    }, 200);
    return () => clearTimeout(timer);
  }, [term, tooShort, open]);
  const shown = useMemo(() => (tooShort ? [] : results), [tooShort, results]);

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
    const q = query.trim().toLowerCase();
    const manager = user.role === "manager";
    const found: Command[] = shown.map((r, i) => ({
      id: `r${i}`, label: r.title, hint: r.subtitle, icon: ICONS[r.type] ?? Search, group: "Results", run: () => router.push(r.href),
    }));
    const actions: Command[] = [
      ...(manager ? [{ id: "plan", label: "Run the morning planning now", hint: "Action", icon: Play, group: "Actions", run: async () => {
        try { await api("/v1/agent/run-morning", { method: "POST" }); toast("Planning finished: see Today"); notifyDataChanged(); }
        catch (e) { toast(e instanceof Error ? e.message : "Planning failed", "error"); }
      } }] : []),
      { id: "count", label: "Record a stock count or waste", hint: "Action", icon: Boxes, group: "Actions", run: () => router.push("/stock") },
      ...(manager ? [
        { id: "invoice", label: "Check an invoice (upload a photo)", hint: "Action", icon: FileUp, group: "Actions", run: () => router.push("/orders") },
        { id: "sales", label: "Import today's sales", hint: "Action", icon: Receipt, group: "Actions", run: () => router.push("/sales") },
      ] : []),
      { id: "agent", label: "New chat with the agent", hint: "Action", icon: MessageSquare, group: "Actions", run: () => openAgent() },
    ].filter((c) => !q || c.label.toLowerCase().includes(q));
    const pages: Command[] = NAV.filter((n) => manager || n.staff)
      .filter((n) => !q || n.label.toLowerCase().includes(q))
      .map((n) => ({ id: n.href, label: n.label, hint: "Page", icon: n.icon, group: "Pages", run: () => router.push(n.href) }));
    const ask: Command[] = q ? [{ id: "ask", label: `Ask the agent: "${query.trim()}"`, hint: "Agent", icon: MessageSquare, group: "Agent", run: () => openAgent(query.trim()) }] : [];
    return [...found, ...actions, ...pages, ...ask];
  }, [query, shown, router, user.role]);

  function close() { setOpen(false); setQuery(""); setActive(0); }
  function choose(c: Command | undefined) { if (!c) return; close(); c.run(); }

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-900/30 p-4 pt-[12vh]" onClick={close}>
      <div role="dialog" aria-label="Search" className="w-full max-w-lg overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-slate-200 px-4">
          <Search className="size-4 text-slate-400" aria-hidden />
          <input ref={input} autoFocus value={query} placeholder="Search items, orders, suppliers, invoices… or ask the agent"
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
        <ul className="max-h-96 overflow-y-auto p-2" role="listbox">
          {searching && shown.length === 0 && <li className="flex items-center gap-2 px-3 py-2 text-xs text-slate-500"><Spinner /> Searching…</li>}
          {commands.length === 0 && !searching && <li className="px-3 py-6 text-center text-sm text-slate-500">No matches.</li>}
          {commands.map((c, i) => {
            const Icon = c.icon;
            const header = i === 0 || commands[i - 1].group !== c.group;
            return (
              <li key={c.id} role="option" aria-selected={i === active}>
                {header && <p className="px-3 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{c.group}</p>}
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
