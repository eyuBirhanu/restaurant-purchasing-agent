import { Suspense } from "react";
import { AuthGate } from "@/components/auth";
import { ChatPanel } from "@/components/chat-panel";
import { MobileNav, Sidebar } from "@/components/layout/sidebar";
import { Toaster } from "@/components/ui/toast";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={null}>
      <AuthGate>
        <div className="flex min-h-screen">
          <Sidebar />
          <main className="min-w-0 flex-1 pb-24 lg:pb-0">
            <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">{children}</div>
          </main>
          <MobileNav />
          <ChatPanel />
          <Toaster />
        </div>
      </AuthGate>
    </Suspense>
  );
}
