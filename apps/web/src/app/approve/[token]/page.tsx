import { Suspense } from "react";
import { ShieldCheck } from "lucide-react";
import { Card, CardBody } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ConfirmApproval } from "./confirm";

export const metadata = { title: "Approve order" };

export default function ApprovePage(props: PageProps<"/approve/[token]">) {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardBody className="space-y-4 py-6">
          <div className="flex items-center gap-2 text-brand-700">
            <ShieldCheck className="size-5" aria-hidden />
            <h1 className="text-base font-semibold">Confirm order approval</h1>
          </div>
          <p className="text-sm text-slate-600">
            Opening this link does not approve anything. Review the order, then confirm.
          </p>
          <Suspense fallback={<Skeleton className="h-24 w-full" />}>
            <ConfirmApproval params={props.params} />
          </Suspense>
        </CardBody>
      </Card>
    </main>
  );
}
