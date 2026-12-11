import { Suspense } from "react";
import { OrderDetail } from "./order-detail";

export default function OrderPage() {
  return <Suspense fallback={null}><OrderDetail /></Suspense>;
}
