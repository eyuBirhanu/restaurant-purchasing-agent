import { Activity } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Activity" };

export default function Page() {
  return (
    <>
      <PageHeader title="Activity" description="Everything the agent did, why, and what it cost." />
      <Card>
        <EmptyState icon={Activity} title="No activity yet" description="Each agent run is recorded here with its steps, permission checks and token usage." />
      </Card>
    </>
  );
}
