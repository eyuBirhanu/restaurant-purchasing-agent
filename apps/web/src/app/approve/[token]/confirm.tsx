"use client";

import { use, useState } from "react";
import { Button } from "@/components/ui/button";

export function ConfirmApproval({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [state] = useState<"idle">("idle");
  return (
    <div className="space-y-3" data-token-length={token.length} data-state={state}>
      <div className="rounded-md border border-dashed border-slate-200 p-4 text-sm text-slate-500">
        Order details load here from the approval link.
      </div>
      <div className="flex gap-2">
        <Button className="flex-1" disabled>Approve and send</Button>
        <Button variant="secondary" disabled>Reject</Button>
      </div>
    </div>
  );
}
