import { ShoppingCart } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Orders" };

export default function Page() {
  return (
    <>
      <PageHeader title="Orders" description="Drafts, approvals, sent orders and deliveries." />
      <Card>
        <EmptyState icon={ShoppingCart} title="No orders yet" description="Orders drafted by the agent, and their delivery status, will appear here." />
      </Card>
    </>
  );
}
