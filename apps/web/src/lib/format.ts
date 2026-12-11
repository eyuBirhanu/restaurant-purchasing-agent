export function money(value: number | string, currency = "USD") {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(Number(value));
}

export function quantity(value: number | string, unit: string) {
  const n = Number(value);
  return `${Number.isInteger(n) ? n : n.toFixed(1)} ${unit}`;
}

export function dateTime(iso: string) {
  return new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
}
