import { cn } from "@/lib/cn";
import type { HTMLAttributes, ReactNode } from "react";
import { InfoTip } from "./info-tip";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-lg border border-slate-200 bg-white shadow-xs", className)} {...props} />;
}

/** Card title. A short description shows under it; a long one moves behind an ⓘ to keep screens calm. */
export function CardHeader({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  const short = description && description.length <= 60;
  return (
    <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-5 py-3.5">
      <div>
        <h2 className="flex items-center gap-1 text-sm font-semibold text-slate-900">
          {title}
          {description && !short && <InfoTip text={description} label={`About ${title}`} />}
        </h2>
        {short && <p className="mt-0.5 text-xs text-slate-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 py-4", className)} {...props} />;
}
