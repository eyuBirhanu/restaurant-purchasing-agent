"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, LogOut, Play, Search, Settings } from "lucide-react";
import { api } from "@/lib/api";
import { notifyDataChanged, useApi } from "@/lib/use-api";
import { openSearch } from "@/lib/events";
import type { Run } from "@/lib/types";
import { cn } from "@/lib/cn";
import { signOut, useMe } from "@/components/auth";
import { Spinner } from "@/components/ui/feedback";
import { toast } from "@/components/ui/toast";
import { current } from "./nav";

type Google = { connected: boolean; email: string | null; last_error: string | null };

function UserMenu() {
  const { user } = useMe();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  const initials = user.name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} className="flex items-center gap-1.5 rounded-md p-1 hover:bg-slate-100" aria-haspopup="menu" aria-expanded={open} aria-label="Account menu">
        <span className="flex size-7 items-center justify-center rounded-full bg-slate-800 text-[11px] font-semibold text-white">{initials}</span>
        <ChevronDown className="hidden size-3.5 text-slate-500 sm:block" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full z-50 mt-1 w-56 rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          <div className="border-b border-slate-100 px-3 py-2">
            <p className="truncate text-sm font-medium">{user.name}</p>
            <p className="truncate text-xs text-slate-500">{user.email} · {user.role === "manager" ? "Manager" : "Kitchen staff"}</p>
          </div>
          {user.role === "manager" && (
            <Link href="/settings" role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50">
              <Settings className="size-4 text-slate-500" /> Rules &amp; settings
            </Link>
          )}
          <button role="menuitem" onClick={signOut} className="flex w-full items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50">
            <LogOut className="size-4 text-slate-500" /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export function TopBar() {
  const pathname = usePathname();
  const { user } = useMe();
  const isManager = user.role === "manager";
  const { group, item } = current(pathname);
  const google = useApi<Google>(isManager ? "/v1/google/status" : null);
  const [running, setRunning] = useState(false);

  async function runPlanning() {
    setRunning(true);
    try {
      const run = await api<Run>("/v1/agent/run-morning", { method: "POST" });
      toast(run.status === "ok" ? "Planning finished: see Today" : run.reply ?? "Planning finished");
      notifyDataChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Planning failed", "error");
    } finally {
      setRunning(false);
    }
  }

  const g = google.data;
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
      <nav aria-label="Breadcrumb" className="min-w-0 flex-1 truncate text-sm">
        {group && <span className="text-slate-400">{group} <span aria-hidden>/</span> </span>}
        <span className="font-medium text-slate-800">{item?.label ?? "Details"}</span>
      </nav>
      <button onClick={openSearch} className="hidden h-8 w-64 items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-2.5 text-sm text-slate-500 hover:border-slate-300 md:flex" aria-label="Search (Ctrl+K)">
        <Search className="size-4" aria-hidden /> <span className="flex-1 text-left">Search or jump to…</span>
        <kbd className="rounded border border-slate-200 bg-white px-1.5 text-[10px] font-medium text-slate-500">Ctrl K</kbd>
      </button>
      <button onClick={openSearch} className="rounded-md p-2 text-slate-600 hover:bg-slate-100 md:hidden" aria-label="Search">
        <Search className="size-4" />
      </button>
      {isManager && g && (
        <Link href="/settings" title={g.connected ? (g.last_error ? `Google: ${g.last_error}` : `Emails send from ${g.email}`) : "Google not connected: emails can't be sent"}
          className="hidden items-center gap-1.5 rounded-md px-2 py-1 text-xs text-slate-600 hover:bg-slate-100 lg:flex">
          <span className={cn("size-2 rounded-full", !g.connected ? "bg-amber-500" : g.last_error ? "bg-red-500" : "bg-emerald-500")} aria-hidden />
          {g.connected ? (g.last_error ? "Email problem" : "Email on") : "Email off"}
        </Link>
      )}
      {isManager && (
        <button onClick={runPlanning} disabled={running} className="hidden h-8 items-center gap-1.5 rounded-md px-3 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 disabled:opacity-50 sm:flex" title="Run the 07:00 planning now">
          {running ? <Spinner /> : <Play className="size-3.5" aria-hidden />} Run planning
        </button>
      )}
      <UserMenu />
    </header>
  );
}
