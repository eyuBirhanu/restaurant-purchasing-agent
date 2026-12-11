import { Suspense } from "react";
import { AuthGate } from "@/components/auth";
import { ApproveView } from "./confirm";

export const metadata = { title: "Review order" };

export default function ApprovePage() {
  return (
    <Suspense fallback={null}>
      <AuthGate><ApproveView /></AuthGate>
    </Suspense>
  );
}
