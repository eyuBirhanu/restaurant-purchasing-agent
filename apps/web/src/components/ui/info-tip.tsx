"use client";

import { useState } from "react";
import { Info } from "lucide-react";

/** A small ⓘ that shows a longer explanation on hover, focus or tap. */
export function InfoTip({ text, label = "More information" }: { text: string; label?: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-flex align-middle" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" aria-label={label} aria-expanded={open} onClick={() => setOpen((o) => !o)} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        className="rounded-full p-0.5 text-slate-400 hover:text-slate-600 focus-visible:outline-2 focus-visible:outline-brand-600">
        <Info className="size-3.5" aria-hidden />
      </button>
      {open && (
        <span role="tooltip" className="absolute left-1/2 top-full z-50 mt-1.5 w-72 -translate-x-1/2 rounded-md bg-slate-900 px-3 py-2 text-xs font-normal leading-relaxed text-white shadow-lg">
          {text}
        </span>
      )}
    </span>
  );
}
