import {
  Activity, BarChart3, Boxes, Percent, ClipboardList, FileSearch, LayoutDashboard, Receipt, Settings, ShoppingCart, Truck,
  type LucideIcon,
} from "lucide-react";

export type NavItem = { href: string; label: string; icon: LucideIcon; staff: boolean };
export type NavGroup = { label: string | null; items: NavItem[] };

export const NAV_GROUPS: NavGroup[] = [
  { label: null, items: [{ href: "/", label: "Today", icon: LayoutDashboard, staff: true }] },
  {
    label: "Buying",
    items: [
      { href: "/plan", label: "Purchasing plan", icon: ClipboardList, staff: false },
      { href: "/orders", label: "Orders", icon: ShoppingCart, staff: true },
      { href: "/suppliers", label: "Suppliers", icon: Truck, staff: false },
    ],
  },
  {
    label: "Checking",
    items: [
      { href: "/invoices", label: "Invoices", icon: FileSearch, staff: false },
      { href: "/stock", label: "Stock & counts", icon: Boxes, staff: true },
      { href: "/sales", label: "Sales import", icon: Receipt, staff: false },
    ],
  },
  {
    label: "Insights",
    items: [
      { href: "/margins", label: "Dish margins", icon: Percent, staff: false },
      { href: "/report", label: "Weekly report", icon: BarChart3, staff: false },
      { href: "/activity", label: "Activity", icon: Activity, staff: false },
    ],
  },
];

export const SETTINGS: NavItem = { href: "/settings", label: "Rules & settings", icon: Settings, staff: false };
export const NAV: NavItem[] = [...NAV_GROUPS.flatMap((g) => g.items), SETTINGS];
export const MOBILE_NAV = ["/", "/orders", "/invoices", "/stock", "/activity"];

export function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname.startsWith(href);
}

export function current(pathname: string): { group: string | null; item: NavItem | undefined } {
  for (const g of NAV_GROUPS) {
    const item = g.items.find((i) => isActive(pathname, i.href));
    if (item) return { group: g.label, item };
  }
  return { group: null, item: isActive(pathname, SETTINGS.href) ? SETTINGS : undefined };
}
