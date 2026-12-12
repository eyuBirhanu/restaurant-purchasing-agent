"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useApi } from "@/lib/use-api";
import type { Order } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { ErrorNote, LoadingRows } from "@/components/ui/feedback";

/** An approval link from an email: check the link, then open the order inside the app,
 *  where the decision is made with the same panel and checks as everywhere else. */
export function ApproveView() {
  const { token } = useParams<{ token: string }>();
  const router = useRouter();
  const { data, error } = useApi<{ order: Order; used: boolean; expires_at: string }>(`/v1/approval-links/${token}`);

  useEffect(() => {
    if (data?.order) router.replace(`/orders/${data.order.id}`);
  }, [data, router]);

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      {!error && <Card><LoadingRows /></Card>}
      <ErrorNote message={error?.message} />
    </div>
  );
}
