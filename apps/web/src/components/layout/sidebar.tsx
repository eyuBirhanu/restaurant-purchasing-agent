"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bot, LogOut } from "lucide-react";
import { cn } from "@/lib/cn";
import { signOut, useMe } from "@/components/auth";
import { MOBILE_NAV, NAV } from "./nav";

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

function useNav() {
  const { user } = useMe();
  return NAV.filter((n) => user.role === "manager" || n.staff);
}

export function Sidebar() {
  const pathname = usePathname();
  const { user, restaurant } = useMe();
  const nav = useNav();
  return (
    <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
      <div className="flex h-14 items-center gap-2 border-b border-slate-200 px-5">
        <div className="flex size-7 items-center justify-center rounded-md bg-brand-600 text-white">
          <Bot className="size-4" aria-hidden />
        </div>
        <div className="leading-tight">
          <p className="text-sm font-semibold">Purchasing Agent</p>
          <p className="text-[11px] text-slate-500">{restaurant.name}</p>
        </div>
      </div>
      <nav className="flex-1 space-y-0.5 overflow-y-auto p-3" aria-label="Main">
        {nav.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className={cn(
              "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
              isActive(pathname, href)
                ? "bg-brand-50 font-medium text-brand-700"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
            )}
          >
            <Icon className="size-4" aria-hidden />
            {label}
          </Link>
        ))}
      </nav>
      <div className="border-t border-slate-200 p-4 text-xs text-slate-500">
        <p className="font-medium text-slate-700">Scheduled runs</p>
        <p>Planning 07:00 · Late deliveries 15:00</p>
        <div className="mt-3 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate font-medium text-slate-700">{user.name}</p>
            <p className="truncate">{user.role === "manager" ? "Owner / manager" : "Kitchen staff"}</p>
          </div>
          <button onClick={signOut} className="rounded p-1.5 hover:bg-slate-100" aria-label="Sign out" title="Sign out">
            <LogOut className="size-4" />
          </button>
        </div>
      </div>
    </aside>
  );
}

export function MobileNav() {
  const pathname = usePathname();
  const nav = useNav().filter((n) => MOBILE_NAV.includes(n.href));
  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-20 flex border-t border-slate-200 bg-white/95 backdrop-blur lg:hidden"
      aria-label="Main"
    >
      {nav.map(({ href, label, icon: Icon }) => (
        <Link
          key={href}
          href={href}
          className={cn(
            "flex flex-1 flex-col items-center gap-0.5 py-2 text-[10px]",
            isActive(pathname, href) ? "text-brand-700" : "text-slate-500",
          )}
        >
          <Icon className="size-5" aria-hidden />
          {label.split(" ")[0]}
        </Link>
      ))}
    </nav>
  );
}
