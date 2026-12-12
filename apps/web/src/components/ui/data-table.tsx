"use client";

import { useRouter } from "next/navigation";
import { Fragment, useMemo, useState, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronDown, ChevronLeft, ChevronRight, ChevronsUpDown, Search, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/cn";
import { EmptyState } from "./empty-state";
import { Skeleton } from "./skeleton";

export type Column<T> = {
  id: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  /** Value to sort by; columns without it can't be sorted. */
  sort?: (row: T) => string | number;
  align?: "left" | "right";
  /** Hide on small screens. */
  hide?: "sm" | "md";
  className?: string;
};

type Props<T> = {
  rows: T[] | undefined;
  columns: Column<T>[];
  rowId: (row: T) => string;
  loading?: boolean;
  /** Text to search in; leave out to hide the search box. */
  searchText?: (row: T) => string;
  searchPlaceholder?: string;
  empty: { icon: LucideIcon; title: string; description?: string; action?: ReactNode };
  /** Extra controls next to the search box (filters, buttons). */
  toolbar?: ReactNode;
  /** Open a page when a row is clicked. */
  rowHref?: (row: T) => string;
  onRowClick?: (row: T) => void;
  /** Show details under a row when it is clicked. */
  expand?: (row: T) => ReactNode;
  pageSize?: number;
  initialSort?: { id: string; desc?: boolean };
  rowClassName?: (row: T) => string | undefined;
};

const HIDE = { sm: "hidden sm:table-cell", md: "hidden md:table-cell" };

/** The one table used across the app: search, sort, pages, loading skeleton and empty state. */
export function DataTable<T>({
  rows, columns, rowId, loading, searchText, searchPlaceholder = "Search…", empty, toolbar, rowHref, onRowClick, expand,
  pageSize = 10, initialSort, rowClassName,
}: Props<T>) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState(initialSort ?? null);
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);

  const filtered = useMemo(() => {
    let out = rows ?? [];
    const q = query.trim().toLowerCase();
    if (q && searchText) out = out.filter((r) => searchText(r).toLowerCase().includes(q));
    const col = sort && columns.find((c) => c.id === sort.id);
    if (col?.sort) {
      const key = col.sort;
      out = [...out].sort((a, b) => {
        const x = key(a), y = key(b);
        const r = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
        return sort!.desc ? -r : r;
      });
    }
    return out;
  }, [rows, query, searchText, sort, columns]);

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const current = Math.min(page, pages - 1);
  const visible = filtered.slice(current * pageSize, current * pageSize + pageSize);
  const clickable = Boolean(rowHref || expand || onRowClick);
  const span = columns.length + (expand ? 1 : 0);

  function activate(r: T, id: string, isOpen: boolean) {
    if (onRowClick) onRowClick(r);
    else if (expand) setOpen(isOpen ? null : id);
    else if (rowHref) router.push(rowHref(r));
  }

  function toggleSort(c: Column<T>) {
    if (!c.sort) return;
    setSort((s) => (s?.id !== c.id ? { id: c.id, desc: false } : s.desc ? null : { id: c.id, desc: true }));
    setPage(0);
  }

  const showToolbar = searchText || toolbar;
  return (
    <div>
      {showToolbar && (
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 px-5 py-3">
          {searchText && (
            <label className="relative flex min-w-48 flex-1 items-center sm:max-w-xs">
              <Search className="pointer-events-none absolute left-2.5 size-4 text-slate-400" aria-hidden />
              <input value={query} onChange={(e) => { setQuery(e.target.value); setPage(0); }} placeholder={searchPlaceholder} aria-label={searchPlaceholder}
                className="h-8 w-full rounded-md border border-slate-200 bg-white pl-8 pr-2 text-sm placeholder:text-slate-400 focus:border-brand-600 focus:outline-none" />
            </label>
          )}
          {toolbar}
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/70 text-left text-xs font-medium text-slate-500">
            <tr>
              {expand && <th className="w-8 px-3" aria-label="Expand" />}
              {columns.map((c) => {
                const active = sort?.id === c.id;
                return (
                  <th key={c.id} scope="col" aria-sort={active ? (sort!.desc ? "descending" : "ascending") : undefined}
                    className={cn("whitespace-nowrap px-5 py-2.5 font-medium", c.align === "right" && "text-right", c.hide && HIDE[c.hide], c.className)}>
                    {c.sort ? (
                      <button onClick={() => toggleSort(c)} className={cn("inline-flex items-center gap-1 hover:text-slate-800", c.align === "right" && "flex-row-reverse", active && "text-slate-800")}>
                        {c.header}
                        {active ? (sort!.desc ? <ArrowDown className="size-3" /> : <ArrowUp className="size-3" />) : <ChevronsUpDown className="size-3 opacity-40" />}
                      </button>
                    ) : c.header}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {loading && !rows ? (
              Array.from({ length: Math.min(pageSize, 6) }).map((_, i) => (
                <tr key={i} className="border-b border-slate-100">
                  {expand && <td className="px-3 py-3"><Skeleton className="size-4" /></td>}
                  {columns.map((c, j) => (
                    <td key={c.id} className={cn("px-5 py-3", c.hide && HIDE[c.hide])}>
                      <Skeleton className={cn("h-4", c.align === "right" ? "ml-auto w-16" : j === 0 ? "w-24" : "w-32")} />
                    </td>
                  ))}
                </tr>
              ))
            ) : visible.length === 0 ? (
              <tr><td colSpan={span}>
                {query ? <EmptyState icon={Search} title="No matches" description={`Nothing matches "${query}".`} /> : <EmptyState {...empty} description={empty.description ?? ""} />}
              </td></tr>
            ) : (
              visible.map((r) => {
                const id = rowId(r);
                const isOpen = open === id;
                return (
                  <Fragment key={id}>
                    <tr
                      onClick={clickable ? () => activate(r, id, isOpen) : undefined}
                      onKeyDown={clickable ? (e) => { if (e.key === "Enter" && e.target === e.currentTarget) activate(r, id, isOpen); } : undefined}
                      tabIndex={clickable ? 0 : undefined}
                      aria-expanded={expand ? isOpen : undefined}
                      className={cn("border-b border-slate-100 transition-colors", clickable && "cursor-pointer hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none", rowClassName?.(r))}
                    >
                      {expand && <td className="px-3 py-3 text-slate-400">{isOpen ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}</td>}
                      {columns.map((c) => (
                        <td key={c.id} className={cn("px-5 py-3 align-middle", c.align === "right" && "text-right tabular-nums", c.hide && HIDE[c.hide], c.className)}>{c.cell(r)}</td>
                      ))}
                    </tr>
                    {expand && isOpen && (
                      <tr className="border-b border-slate-100 bg-slate-50/60"><td colSpan={span} className="px-6 py-4">{expand(r)}</td></tr>
                    )}
                  </Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>
      {filtered.length > pageSize && (
        <div className="flex items-center justify-between gap-2 border-t border-slate-100 px-5 py-2.5 text-xs text-slate-500">
          <span>{current * pageSize + 1}–{Math.min(filtered.length, (current + 1) * pageSize)} of {filtered.length}</span>
          <div className="flex items-center gap-1">
            <button onClick={() => setPage(current - 1)} disabled={current === 0} className="rounded-md p-1.5 hover:bg-slate-100 disabled:opacity-40" aria-label="Previous page"><ChevronLeft className="size-4" /></button>
            <span className="px-1 tabular-nums">Page {current + 1} of {pages}</span>
            <button onClick={() => setPage(current + 1)} disabled={current >= pages - 1} className="rounded-md p-1.5 hover:bg-slate-100 disabled:opacity-40" aria-label="Next page"><ChevronRight className="size-4" /></button>
          </div>
        </div>
      )}
    </div>
  );
}
