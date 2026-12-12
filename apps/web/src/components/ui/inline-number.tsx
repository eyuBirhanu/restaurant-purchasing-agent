"use client";

import { useState } from "react";
import { Check, Pencil, X } from "lucide-react";
import { ApiRequestError } from "@/lib/api";
import { notifyDataChanged } from "@/lib/use-api";
import { toast } from "@/components/ui/toast";
import { Spinner } from "@/components/ui/feedback";

/** A value with a small edit button. Saving calls the API, shows "Saved" and refreshes screens. */
export function InlineNumber({ value, display, onSave, success, label, editable = true, min = 0, step = "any", suffix }: {
  value: number; display: React.ReactNode; onSave: (v: number) => Promise<unknown>; success: string;
  label: string; editable?: boolean; min?: number; step?: string; suffix?: string;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(String(value));
  const [busy, setBusy] = useState(false);
  if (!editable) return <>{display}</>;
  if (!editing) {
    return (
      <span className="group inline-flex items-center gap-1">
        {display}
        <button type="button" onClick={(e) => { e.stopPropagation(); setDraft(String(value)); setEditing(true); }}
          className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-brand-700" aria-label={`Edit ${label}`} title={`Edit ${label}`}>
          <Pencil className="size-3.5" />
        </button>
      </span>
    );
  }
  async function save() {
    const n = Number(draft);
    if (!Number.isFinite(n) || n < min) { toast(`${label}: enter a number of at least ${min}.`, "error"); return; }
    setBusy(true);
    try {
      await onSave(n);
      toast(success);
      setEditing(false);
      notifyDataChanged();
    } catch (e) {
      toast(e instanceof ApiRequestError ? e.message : "Couldn't save.", "error");
    } finally {
      setBusy(false);
    }
  }
  return (
    <form className="inline-flex items-center gap-1" onClick={(e) => e.stopPropagation()} onSubmit={(e) => { e.preventDefault(); save(); }}>
      <input autoFocus type="number" inputMode="decimal" step={step} min={min} value={draft} onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && setEditing(false)} aria-label={label}
        className="h-7 w-24 rounded border border-slate-300 px-2 text-right text-sm tabular-nums focus:border-brand-600 focus:outline-none" />
      {suffix && <span className="text-xs text-slate-500">{suffix}</span>}
      <button type="submit" disabled={busy} className="rounded bg-brand-600 p-1 text-white hover:bg-brand-700 disabled:opacity-50" aria-label="Save">
        {busy ? <Spinner /> : <Check className="size-3.5" />}
      </button>
      <button type="button" onClick={() => setEditing(false)} className="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Cancel">
        <X className="size-3.5" />
      </button>
    </form>
  );
}
