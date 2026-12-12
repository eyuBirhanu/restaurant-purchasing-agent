import type { ReactNode } from "react";
import { InfoTip } from "@/components/ui/info-tip";

/** Page title with an optional ⓘ explanation and actions on the right. */
export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <h1 className="flex items-center gap-1.5 text-xl font-semibold tracking-tight text-slate-900">
        {title}
        {description && <InfoTip text={description} label={`About ${title}`} />}
      </h1>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}
