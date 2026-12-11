import { Activity, Boxes, LayoutDashboard, MessageSquare, Settings, ShoppingCart, Truck } from "lucide-react";

export const NAV = [
  { href: "/", label: "Today", icon: LayoutDashboard },
  { href: "/orders", label: "Orders", icon: ShoppingCart },
  { href: "/inventory", label: "Inventory", icon: Boxes },
  { href: "/chat", label: "Chat", icon: MessageSquare },
  { href: "/suppliers", label: "Suppliers", icon: Truck },
  { href: "/activity", label: "Activity", icon: Activity },
  { href: "/settings", label: "Settings", icon: Settings },
] as const;
