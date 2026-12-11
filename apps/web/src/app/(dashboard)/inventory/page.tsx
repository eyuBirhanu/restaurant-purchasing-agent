import { Boxes } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Inventory" };

export default function Page() {
  return (
    <>
      <PageHeader title="Inventory" description="Stock levels against each item's reorder point." />
      <Card>
        <EmptyState icon={Boxes} title="No items yet" description="Add items with their par level and supplier, or load the demo restaurant." />
      </Card>
    </>
  );
}
