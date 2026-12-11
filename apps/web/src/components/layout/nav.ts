import {
  Activity, BarChart3, Boxes, Percent, ClipboardList, FileSearch, LayoutDashboard, Receipt, Settings, ShoppingCart, Truck,
} from "lucide-react";

export const NAV = [
  { href: "/", label: "Today", icon: LayoutDashboard, staff: true },
  { href: "/plan", label: "Purchasing plan", icon: ClipboardList, staff: false },
  { href: "/orders", label: "Orders", icon: ShoppingCart, staff: true },
  { href: "/invoices", label: "Invoice check", icon: FileSearch, staff: false },
  { href: "/stock", label: "Stock & counts", icon: Boxes, staff: true },
  { href: "/sales", label: "Sales import", icon: Receipt, staff: false },
  { href: "/margins", label: "Dish margins", icon: Percent, staff: false },
  { href: "/suppliers", label: "Suppliers", icon: Truck, staff: false },
  { href: "/report", label: "Weekly report", icon: BarChart3, staff: false },
  { href: "/activity", label: "Activity", icon: Activity, staff: false },
  { href: "/settings", label: "Rules & settings", icon: Settings, staff: false },
] as const;

export const MOBILE_NAV = ["/", "/orders", "/invoices", "/stock", "/activity"];
