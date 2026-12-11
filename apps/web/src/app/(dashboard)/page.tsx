import { AlertTriangle, CheckCircle2, Clock, PackageSearch, ShoppingCart, Wallet } from "lucide-react";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Stat } from "@/components/ui/stat";

export const metadata = { title: "Today" };

export default function TodayPage() {
  return (
    <>
      <PageHeader title="Today" description="What the agent prepared this morning and what needs your attention." />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Awaiting approval" value="—" hint="Orders ready to send" icon={Clock} />
        <Stat label="Low stock items" value="—" hint="Below reorder point" icon={AlertTriangle} />
        <Stat label="Spent this week" value="—" hint="Against weekly budget" icon={Wallet} />
        <Stat label="On-time deliveries" value="—" hint="Last 30 days" icon={CheckCircle2} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Orders awaiting approval" description="Drafted by the agent at 07:00" />
          <EmptyState icon={ShoppingCart} title="Nothing to approve" description="The agent checks stock every morning at 07:00 and drafts orders when items run low." />
        </Card>
        <Card>
          <CardHeader title="Running low" />
          <EmptyState icon={PackageSearch} title="Stock looks healthy" description="Items below their reorder point will appear here." />
        </Card>
      </div>
      <Card className="mt-6">
        <CardHeader title="Morning briefing" description="Summary emailed to the manager" />
        <CardBody className="text-sm text-slate-500">The next briefing will appear here after the 07:00 run.</CardBody>
      </Card>
    </>
  );
}
