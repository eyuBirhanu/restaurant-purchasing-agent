import type { ReactNode } from "react";
import { InfoTip } from "@/components/ui/info-tip";

/** Page title, one short visible line saying what the page is for, an optional ⓘ with the
 *  details, and actions on the right. */
export function PageHeader({ title, subtitle, description, actions }: { title: ReactNode; subtitle?: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <h1 className="flex items-center gap-1.5 text-xl font-semibold tracking-tight text-slate-900">
          {title}
          {description && <InfoTip text={description} label="About this page" />}
        </h1>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}
