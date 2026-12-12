import { cn } from "@/lib/cn";

/** A row of mutually exclusive filter buttons. */
export function FilterChips({ options, value, onChange }: { options: readonly (readonly [string, string])[]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1" role="group" aria-label="Filter">
      {options.map(([v, text]) => (
        <button key={v} onClick={() => onChange(v)} aria-pressed={value === v}
          className={cn("h-8 rounded-md px-2.5 text-xs font-medium transition-colors", value === v ? "bg-brand-600 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100")}>
          {text}
        </button>
      ))}
    </div>
  );
}
