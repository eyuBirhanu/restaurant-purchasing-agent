"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, session } from "@/lib/api";
import type { User } from "@/lib/types";
import { Spinner } from "@/components/ui/feedback";

type Me = { user: User; restaurant: { id: string; name: string; currency: string } };
const AuthContext = createContext<Me | null>(null);

export function useMe(): Me {
  const me = useContext(AuthContext);
  if (!me) throw new Error("useMe outside AuthGate");
  return me;
}

export function AuthGate({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!session.get()) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
      return;
    }
    api<Me>("/v1/auth/me").then(setMe).catch(() => undefined);
  }, [router, pathname]);

  if (!me) {
    return (
      <div className="flex min-h-screen items-center justify-center gap-2 text-sm text-slate-500">
        <Spinner /> Loading…
      </div>
    );
  }
  return <AuthContext.Provider value={me}>{children}</AuthContext.Provider>;
}

export function signOut() {
  session.clear();
  window.location.replace("/login");
}
