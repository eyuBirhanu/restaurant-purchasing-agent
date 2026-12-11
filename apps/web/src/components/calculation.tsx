import type { Calculation } from "@/lib/types";
import { day, qty } from "@/lib/format";

/** Shows exactly how an order quantity was calculated. */
export function CalculationView({ calc, unit }: { calc: Calculation; unit: string }) {
  if (calc.order_quantity === undefined) return <p className="text-xs text-slate-500">Entered manually.</p>;
  const rows: [string, string, string][] = [
    ["D", "Forecast daily use", qty(calc.daily_need, unit)],
    ["L + R", "Days until the following delivery", `${calc.lead_days} + ${calc.review_days} days`],
    ["S", "Safety buffer", qty(calc.safety, unit)],
    ["I", "In stock now", qty(calc.on_hand, unit)],
    ["O", "On order, arriving in time", qty(calc.on_order_in_time, unit)],
  ];
  return (
    <div className="grid gap-4 text-xs md:grid-cols-2">
      <div>
        <p className="font-mono text-[11px] text-slate-500">{calc.formula}</p>
        <table className="mt-2 w-full">
          <tbody>
            {rows.map(([sym, name, value]) => (
              <tr key={sym} className="border-b border-slate-100">
                <td className="py-1 pr-2 font-mono text-slate-500">{sym}</td>
                <td className="py-1 pr-2 text-slate-600">{name}</td>
                <td className="py-1 text-right tabular-nums">{value}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 rounded bg-slate-50 px-2 py-1.5 font-mono text-[11px]">{calc.text}</p>
        {!!calc.on_order_late && (
          <p className="mt-1 text-amber-700">{qty(calc.on_order_late, unit)} on order isn&apos;t counted: it won&apos;t arrive in time (late or short-delivered).</p>
        )}
      </div>
      {calc.days && (
        <div>
          <p className="font-medium text-slate-600">Forecast by day (trend ×{calc.trend})</p>
          <table className="mt-2 w-full">
            <thead className="text-slate-400"><tr><th className="py-1 text-left font-normal">Day</th><th className="text-right font-normal">Same weekday avg</th><th className="text-right font-normal">Adjustments</th><th className="text-right font-normal">Forecast</th></tr></thead>
            <tbody>
              {calc.days.map((d) => (
                <tr key={d.date} className="border-b border-slate-100">
                  <td className="py-1">{day(d.date)}</td>
                  <td className="text-right tabular-nums">{qty(d.base, unit)}</td>
                  <td className="text-right text-slate-500">
                    {[d.holiday && `holiday: ${d.holiday}`, d.rain !== null && d.rain >= 60 && `rain ${d.rain}%`].filter(Boolean).join(", ") || "none"}
                  </td>
                  <td className="text-right tabular-nums">{qty(d.forecast, unit)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
