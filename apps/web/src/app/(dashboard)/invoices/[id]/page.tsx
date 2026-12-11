import { Suspense } from "react";
import { InvoiceDetail } from "./invoice-detail";

export default function InvoicePage() {
  return <Suspense fallback={null}><InvoiceDetail /></Suspense>;
}
