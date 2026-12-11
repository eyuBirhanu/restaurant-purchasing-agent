import { Suspense } from "react";
import { MobileNav, Sidebar } from "@/components/layout/sidebar";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <Suspense fallback={<div className="hidden w-60 shrink-0 border-r border-slate-200 bg-white lg:block" />}>
        <Sidebar />
      </Suspense>
      <main className="min-w-0 flex-1 pb-20 lg:pb-0">
        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</div>
      </main>
      <Suspense fallback={null}>
        <MobileNav />
      </Suspense>
    </div>
  );
}
