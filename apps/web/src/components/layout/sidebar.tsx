"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Bot, ChevronsLeft, ChevronsRight } from "lucide-react";
import { cn } from "@/lib/cn";
import { useMe } from "@/components/auth";
import { MOBILE_NAV, NAV, NAV_GROUPS, SETTINGS, isActive, type NavItem } from "./nav";

const KEY = "rpa.sidebar.collapsed";

function allowed(role: string) {
  return (n: NavItem) => role === "manager" || n.staff;
}

function NavLink({ item, collapsed, pathname }: { item: NavItem; collapsed: boolean; pathname: string }) {
  const active = isActive(pathname, item.href);
  const Icon = item.icon;
  return (
    <Link
      href={item.href}
      title={collapsed ? item.label : undefined}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex h-8 items-center gap-2.5 rounded-md px-2.5 text-sm transition-colors",
        collapsed && "justify-center px-0",
        active ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
      )}
    >
      <Icon className="size-4 shrink-0" aria-hidden />
      {!collapsed && <span className="truncate">{item.label}</span>}
    </Link>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const { user, restaurant } = useMe();
  const [collapsed, setCollapsed] = useState(() => typeof window !== "undefined" && localStorage.getItem(KEY) === "1");
  useEffect(() => {
    localStorage.setItem(KEY, collapsed ? "1" : "0");
  }, [collapsed]);
  const ok = allowed(user.role);
  return (
    <aside className={cn("sticky top-0 hidden h-screen shrink-0 flex-col border-r border-slate-200 bg-white transition-[width] lg:flex", collapsed ? "w-16" : "w-56")}>
      <div className={cn("flex h-14 items-center gap-2 border-b border-slate-200", collapsed ? "justify-center" : "px-4")}>
        <div className="flex size-7 shrink-0 items-center justify-center rounded-md bg-brand-600 text-white">
          <Bot className="size-4" aria-hidden />
        </div>
        {!collapsed && (
          <div className="min-w-0 leading-tight">
            <p className="truncate text-sm font-semibold">Purchasing Agent</p>
            <p className="truncate text-[11px] text-slate-500">{restaurant.name}</p>
          </div>
        )}
      </div>
      <nav className="flex-1 space-y-4 overflow-y-auto p-2.5" aria-label="Main">
        {NAV_GROUPS.map((g) => {
          const items = g.items.filter(ok);
          if (!items.length) return null;
          return (
            <div key={g.label ?? "top"} className="space-y-0.5">
              {g.label && !collapsed && <p className="px-2.5 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{g.label}</p>}
              {g.label && collapsed && <div className="mx-3 mb-1 border-t border-slate-100" />}
              {items.map((i) => <NavLink key={i.href} item={i} collapsed={collapsed} pathname={pathname} />)}
            </div>
          );
        })}
      </nav>
      <div className="space-y-0.5 border-t border-slate-200 p-2.5">
        {ok(SETTINGS) && <NavLink item={SETTINGS} collapsed={collapsed} pathname={pathname} />}
        <button
          onClick={() => setCollapsed((c) => !c)}
          className={cn("flex h-8 w-full items-center gap-2.5 rounded-md px-2.5 text-sm text-slate-500 hover:bg-slate-100", collapsed && "justify-center px-0")}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronsRight className="size-4" /> : <><ChevronsLeft className="size-4" /> Collapse</>}
        </button>
      </div>
    </aside>
  );
}

export function MobileNav() {
  const pathname = usePathname();
  const { user } = useMe();
  const nav = NAV.filter(allowed(user.role)).filter((n) => MOBILE_NAV.includes(n.href));
  return (
    <nav className="fixed inset-x-0 bottom-0 z-20 flex border-t border-slate-200 bg-white/95 backdrop-blur lg:hidden" aria-label="Main">
      {nav.map(({ href, label, icon: Icon }) => (
        <Link key={href} href={href} className={cn("flex flex-1 flex-col items-center gap-0.5 py-2 text-[10px]", isActive(pathname, href) ? "text-brand-700" : "text-slate-500")}>
          <Icon className="size-5" aria-hidden />
          {label.split(" ")[0]}
        </Link>
      ))}
    </nav>
  );
}
