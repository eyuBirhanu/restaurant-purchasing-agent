import { Suspense } from "react";
import { FileText } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";

async function OrderDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <>
      <PageHeader title={`Order ${id}`} description="Lines, calculation, approval history and supplier replies." />
      <Card>
        <EmptyState icon={FileText} title="Order not found" description="This order doesn't exist or hasn't been created yet." />
      </Card>
    </>
  );
}

export default function OrderPage(props: PageProps<"/orders/[id]">) {
  return (
    <Suspense fallback={<Skeleton className="h-40 w-full" />}>
      <OrderDetail params={props.params} />
    </Suspense>
  );
}
