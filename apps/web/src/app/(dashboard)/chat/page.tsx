import { MessageSquare } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata = { title: "Chat" };

export default function Page() {
  return (
    <>
      <PageHeader title="Chat" description="Tell the agent what was used or delivered, or ask about stock." />
      <Card>
        <EmptyState icon={MessageSquare} title="Start a conversation" description="Try: “used 10 kg onions and 3 crates of tomatoes” or “what should I order today?”" />
      </Card>
    </>
  );
}
