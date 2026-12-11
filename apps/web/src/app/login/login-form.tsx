"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Bot } from "lucide-react";
import { api, API_URL, session } from "@/lib/api";
import { useAction } from "@/lib/use-api";
import { Button } from "@/components/ui/button";
import { ErrorNote } from "@/components/ui/feedback";

const ERRORS: Record<string, string> = {
  google_cancelled: "Google sign-in was cancelled.",
  google_failed: "Google sign-in failed. Please try again.",
  not_registered: "That Google account isn't registered as an owner or manager.",
};

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next") || "/";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run, setError } = useAction();

  useEffect(() => {
    const hash = new URLSearchParams(window.location.hash.slice(1));
    const token = hash.get("token");
    if (token) {
      session.set(token);
      window.history.replaceState(null, "", "/login");
      router.replace("/");
    }
    const e = params.get("error");
    if (e) setError(ERRORS[e] ?? "Sign-in failed.");
  }, [params, router, setError]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const result = await run(() =>
      api<{ token: string }>("/v1/auth/login", { method: "POST", json: { email, password } }),
    );
    if (result) {
      session.set(result.token);
      router.replace(next.startsWith("/") ? next : "/");
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-2">
          <div className="flex size-9 items-center justify-center rounded-lg bg-brand-600 text-white">
            <Bot className="size-5" aria-hidden />
          </div>
          <div>
            <h1 className="text-lg font-semibold">Purchasing Agent</h1>
            <p className="text-xs text-slate-500">AI purchasing & inventory for restaurants</p>
          </div>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-sm font-semibold">Sign in</h2>
          <form onSubmit={submit} className="mt-4 space-y-3">
            <label className="block text-xs font-medium text-slate-600">
              Email
              <input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-slate-300 px-3 text-sm focus:border-brand-600 focus:outline-none" />
            </label>
            <label className="block text-xs font-medium text-slate-600">
              Password
              <input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-slate-300 px-3 text-sm focus:border-brand-600 focus:outline-none" />
            </label>
            <ErrorNote message={error} />
            <Button type="submit" disabled={busy} className="w-full">{busy ? "Signing in…" : "Sign in"}</Button>
          </form>
          <div className="my-4 flex items-center gap-3 text-xs text-slate-400">
            <div className="h-px flex-1 bg-slate-200" /> or <div className="h-px flex-1 bg-slate-200" />
          </div>
          <a href={`${API_URL}/v1/auth/google/start`}
            className="flex h-9 w-full items-center justify-center rounded-md text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50">
            Sign in with Google (owner)
          </a>
        </div>
        <p className="mt-4 text-center text-xs text-slate-500">
          Demo restaurant with fictional data. Kitchen staff can record deliveries and counts; only managers approve.
        </p>
      </div>
    </div>
  );
}
