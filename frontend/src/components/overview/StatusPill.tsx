import { CheckCircle2, CircleDashed, ReceiptText, XCircle, type LucideIcon } from "lucide-react";
import { STATUS_LABELS } from "@/lib/orders";
import type { FlowStatus } from "@/lib/types";

const STYLES: Record<FlowStatus, { icon: LucideIcon; className: string }> = {
  no_delivery: { icon: CircleDashed, className: "bg-slate-100 text-slate-700" },
  not_invoiced: { icon: ReceiptText, className: "bg-amber-100 text-amber-900" },
  invoice_cancelled: { icon: XCircle, className: "bg-rose-100 text-rose-800" },
  invoiced: { icon: CheckCircle2, className: "bg-emerald-100 text-emerald-800" },
};

export default function StatusPill({ status }: { status: FlowStatus }) {
  const { icon: Icon, className } = STYLES[status];
  return (
    <span className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${className}`}>
      <Icon size={11} aria-hidden /> {STATUS_LABELS[status]}
    </span>
  );
}
