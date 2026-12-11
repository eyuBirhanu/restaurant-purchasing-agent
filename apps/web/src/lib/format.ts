export function etb(value: number | string | null | undefined, decimals = 0) {
  if (value === null || value === undefined) return "-";
  return `ETB\u00a0${Number(value).toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: 2 })}`;
}

export function qty(value: number | string | null | undefined, unit?: string) {
  if (value === null || value === undefined) return "-";
  const n = Number(value);
  const text = Number.isInteger(n) ? String(n) : n.toFixed(n < 10 ? 2 : 1).replace(/\.?0+$/, "");
  return unit ? `${text} ${unit === "l" ? "L" : unit}` : text;
}

export function dateTime(iso: string | null | undefined) {
  if (!iso) return "-";
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}

export function day(iso: string | null | undefined) {
  if (!iso) return "-";
  return new Intl.DateTimeFormat("en-GB", { weekday: "short", day: "numeric", month: "short" }).format(new Date(iso));
}

export function label(text: string) {
  return text.replaceAll("_", " ");
}
