import { Settings } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Settings" };

export default function Page() {
  return (
    <>
      <PageHeader title="Settings" description="Restaurant details, weekly budget, permissions and Google connection." />
      <Card>
        <EmptyState icon={Settings} title="Settings coming soon" description="Restaurant details, budget, standing permissions and the Google connection will be managed here." />
      </Card>
    </>
  );
}
