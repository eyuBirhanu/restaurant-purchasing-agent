import type { Calculation } from "@/lib/types";
import { day, qty } from "@/lib/format";

function Row({ label, value, note, strong }: { label: string; value: string; note?: string; strong?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-slate-100 py-2 text-sm">
      <span className="text-slate-600">{label}{note && <span className="block text-xs text-slate-400">{note}</span>}</span>
      <span className={strong ? "font-semibold tabular-nums text-slate-900" : "tabular-nums text-slate-800"}>{value}</span>
    </div>
  );
}

/** How an order quantity was worked out, in plain steps, then the forecast behind it. */
export function CalculationView({ calc, unit }: { calc: Calculation; unit: string }) {
  if (calc.order_quantity === undefined) return <p className="text-sm text-slate-500">This quantity was entered by hand.</p>;
  const days = (calc.lead_days ?? 0) + (calc.review_days ?? 0);
  const cover = (calc.daily_need ?? 0) * days + (calc.safety ?? 0);
  const short = Math.max(0, cover - (calc.on_hand ?? 0) - (calc.on_order_in_time ?? 0));
  return (
    <div className="space-y-6">
      <div className="rounded-lg bg-brand-50 px-4 py-3">
        <p className="text-xs font-medium uppercase tracking-wide text-brand-700">Order</p>
        <p className="text-2xl font-semibold text-slate-900">{qty(calc.order_quantity, unit)}</p>
        {!!calc.pack_size && calc.pack_size > 1 && <p className="text-xs text-slate-500">Rounded up to whole packs of {qty(calc.pack_size, unit)}</p>}
      </div>

      <section>
        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">How much we need</h3>
        <Row label="Expected use per day" value={qty(calc.daily_need, unit)} note={calc.trend && calc.trend !== 1 ? `Same weekday average, trend ×${calc.trend}` : "Same weekday average"} />
        <Row label="Days to cover" value={`${days} day${days === 1 ? "" : "s"}`} note={`${calc.lead_days} until delivery + ${calc.review_days} until the next one`} />
        <Row label="Safety buffer" value={qty(calc.safety, unit)} />
        <Row label="Needed to stay safe" value={qty(cover, unit)} strong />
      </section>

      <section>
        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">What we already have</h3>
        <Row label="In stock now" value={`− ${qty(calc.on_hand, unit)}`} />
        <Row label="On order, arriving in time" value={`− ${qty(calc.on_order_in_time, unit)}`} />
        {!!calc.on_order_late && <p className="py-1 text-xs text-amber-700">{qty(calc.on_order_late, unit)} more is on order but won&apos;t arrive in time, so it isn&apos;t counted.</p>}
        <Row label="Short by" value={qty(short, unit)} strong />
      </section>

      {calc.days && calc.days.length > 0 && (
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Forecast by day</h3>
          <table className="w-full text-sm">
            <thead className="text-xs text-slate-400"><tr><th className="py-1 text-left font-normal">Day</th><th className="text-right font-normal">Usual</th><th className="text-right font-normal">Adjusted for</th><th className="text-right font-normal">Expected</th></tr></thead>
            <tbody>
              {calc.days.map((d) => (
                <tr key={d.date} className="border-t border-slate-100">
                  <td className="py-1.5">{day(d.date)}</td>
                  <td className="text-right tabular-nums text-slate-500">{qty(d.base, unit)}</td>
                  <td className="text-right text-xs text-slate-500">{[d.holiday && d.holiday, d.rain !== null && d.rain >= 60 && `rain ${d.rain}%`].filter(Boolean).join(", ") || "-"}</td>
                  <td className="text-right tabular-nums">{qty(d.forecast, unit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {calc.text && (
        <details className="text-xs text-slate-500">
          <summary className="cursor-pointer select-none hover:text-slate-700">Show the formula</summary>
          <p className="mt-2 font-mono">{calc.formula}</p>
          <p className="mt-1 rounded bg-slate-50 px-2 py-1.5 font-mono">{calc.text}</p>
        </details>
      )}
    </div>
  );
}
