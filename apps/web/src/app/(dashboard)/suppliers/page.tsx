import { Truck } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Suppliers" };

export default function Page() {
  return (
    <>
      <PageHeader title="Suppliers" description="Who you buy from, their delivery times and prices." />
      <Card>
        <EmptyState icon={Truck} title="No suppliers yet" description="Add suppliers with their email and delivery time." />
      </Card>
    </>
  );
}
