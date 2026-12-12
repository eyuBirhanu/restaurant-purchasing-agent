"use client";

import Link from "next/link";
import { useState } from "react";
import { Lightbulb, X } from "lucide-react";

const KEY = "rpa.guide.hidden";

const MANAGER = [
  <>Every morning at <strong>07:00</strong> the agent plans orders, emails suppliers the ones within <Link href="/settings" className="underline">your rules</Link>, and emails you a summary.</>,
  <><strong>Needs your decision</strong> (below) lists what it stopped for: held orders, invoice overcharges and stock gaps, biggest money first.</>,
  <>When a delivery arrives, open the order, record what came, and upload the invoice photo. The agent checks every line.</>,
  <>Or just tell the agent: <strong>Ask the agent</strong> (bottom right) can approve orders, change rules, recipes and prices, and record counts. Anything important waits for your Confirm.</>,
];
const STAFF = [
  <>Count the items on the <Link href="/stock" className="underline">Stock &amp; counts</Link> page; the agent suggests the 3 most worth counting.</>,
  <>Record waste and deliveries as they happen, so the morning plan uses real numbers.</>,
  <>Or tell the agent: &ldquo;chicken count is 25 kg&rdquo;, &ldquo;2 kg tomatoes spoiled&rdquo;. Approvals stay with the manager.</>,
];

export function GettingStarted({ manager }: { manager: boolean }) {
  const [hidden, setHidden] = useState(() => typeof window !== "undefined" && localStorage.getItem(KEY) === "1");
  if (hidden) return null;
  const steps = manager ? MANAGER : STAFF;
  return (
    <section className="relative rounded-lg border border-brand-500/30 bg-brand-50 p-4 text-sm text-slate-700" aria-label="How this works">
      <button onClick={() => { localStorage.setItem(KEY, "1"); setHidden(true); }} className="absolute right-2 top-2 rounded p-1 text-slate-500 hover:bg-white" aria-label="Hide this guide" title="Hide this guide">
        <X className="size-4" />
      </button>
      <p className="mb-2 flex items-center gap-2 font-semibold text-slate-900"><Lightbulb className="size-4 text-brand-600" aria-hidden /> How the agent works with you</p>
      <ol className="list-decimal space-y-1 pl-5">
        {steps.map((s, i) => <li key={i}>{s}</li>)}
      </ol>
    </section>
  );
}
