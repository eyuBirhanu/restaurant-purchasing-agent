"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { cn } from "@/lib/cn";

type Toast = { id: number; text: string; tone: "ok" | "error" };
const EVENT = "rpa:toast";

/** Show a short confirmation ("Saved") at the bottom of the screen. */
export function toast(text: string, tone: Toast["tone"] = "ok") {
  window.dispatchEvent(new CustomEvent(EVENT, { detail: { text, tone } }));
}

export function Toaster() {
  const [items, setItems] = useState<Toast[]>([]);
  useEffect(() => {
    const on = (e: Event) => {
      const { text, tone } = (e as CustomEvent).detail;
      const id = Date.now() + Math.random();
      setItems((all) => [...all.slice(-2), { id, text, tone }]);
      setTimeout(() => setItems((all) => all.filter((t) => t.id !== id)), 4000);
    };
    window.addEventListener(EVENT, on);
    return () => window.removeEventListener(EVENT, on);
  }, []);
  return (
    <div className="pointer-events-none fixed bottom-24 left-1/2 z-50 flex -translate-x-1/2 flex-col items-center gap-2 lg:bottom-6" role="status" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={cn("flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium text-white shadow-lg", t.tone === "ok" ? "bg-slate-900" : "bg-red-700")}>
          {t.tone === "ok" ? <CheckCircle2 className="size-4 text-emerald-400" aria-hidden /> : <XCircle className="size-4" aria-hidden />}
          {t.text}
        </div>
      ))}
    </div>
  );
}
