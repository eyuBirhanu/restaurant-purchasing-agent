"use client";

import Link from "next/link";

/** Shown when a screen fails to load. The rest of the app keeps working. */
export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="flex min-h-[60vh] flex-col items-center justify-center gap-3 p-6 text-center">
      <p className="text-sm font-medium text-brand-700">Something went wrong</p>
      <h1 className="text-xl font-semibold">This screen couldn&apos;t load</h1>
      <p className="max-w-sm text-sm text-slate-600">Nothing was changed. Try again; if it keeps happening, the server may be waking up (about 30 seconds).</p>
      <div className="flex gap-3">
        <button onClick={reset} className="rounded-md bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700">Try again</button>
        <Link href="/" className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50">Go to Today</Link>
      </div>
    </main>
  );
}
