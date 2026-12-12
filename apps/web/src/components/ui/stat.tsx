import type { LucideIcon } from "lucide-react";
import { Card } from "./card";
import { Skeleton } from "./skeleton";

/** A key number. Shows a skeleton while loading instead of "…". */
export function Stat({ label, value, hint, icon: Icon, loading }: { label: string; value: string; hint?: string; icon?: LucideIcon; loading?: boolean }) {
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-slate-500">{label}</p>
        {Icon && <Icon className="size-4 text-slate-400" aria-hidden />}
      </div>
      {loading ? <Skeleton className="mt-2.5 h-7 w-24" /> : <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums">{value}</p>}
      {hint && (loading ? <Skeleton className="mt-2 h-3 w-32" /> : <p className="mt-1 text-xs text-slate-500">{hint}</p>)}
    </Card>
  );
}
