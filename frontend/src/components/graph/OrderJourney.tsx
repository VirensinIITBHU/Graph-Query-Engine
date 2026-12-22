"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, CircleX, Loader2 } from "lucide-react";
import { api, describeError } from "@/lib/api";
import type { OrderJourney as Journey } from "@/lib/types";

const STEP_HELP: Record<Journey["steps"][number]["name"], string> = {
  Customer: "Who ordered",
  Order: "What was requested",
  Delivery: "Goods shipped",
  Billing: "Invoice sent",
  Accounting: "Payment booked",
};

/** The order's path from customer to accounting, as five plain steps. A missing step is where the flow stopped. */
export default function OrderJourney({ orderId }: { orderId: string }) {
  const [journey, setJourney] = useState<Journey | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .journey(orderId)
      .then((j) => !cancelled && setJourney(j))
      .catch((err) => !cancelled && setError(describeError(err)));
    return () => {
      cancelled = true;
    };
  }, [orderId]);

  if (error) return <p className="text-amber-300">{error}</p>;
  if (!journey) {
    return (
      <p className="flex items-center gap-2 text-slate-400">
        <Loader2 size={14} className="animate-spin" /> Loading the order’s steps…
      </p>
    );
  }

  return (
    <section aria-label="Order journey">
      <p
        className={`mb-2 rounded px-2 py-1 text-[11px] font-medium ${
          journey.complete ? "bg-emerald-500/15 text-emerald-300" : "bg-amber-500/15 text-amber-300"
        }`}
      >
        {journey.complete
          ? "Complete: shipped, invoiced and booked"
          : `Stopped at ${journey.stopped_at}: this step has no record`}
      </p>
      <ol className="space-y-1.5">
        {journey.steps.map((step) => {
          const done = step.ids.length > 0;
          return (
            <li key={step.name} className="flex items-start gap-2">
              {done ? (
                <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-400" />
              ) : (
                <CircleX size={15} className="mt-0.5 shrink-0 text-rose-400" />
              )}
              <div className="min-w-0">
                <p className="text-slate-100">
                  {step.name} <span className="text-slate-500">— {STEP_HELP[step.name]}</span>
                </p>
                <p className="truncate font-mono text-[11px] text-slate-400">
                  {done ? step.ids.join(", ") : "none yet"}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
      {journey.amount && (
        <p className="mt-2 text-slate-400">
          Order value: <span className="text-slate-100">{journey.amount}</span>
          {journey.products.length > 0 && <> · {journey.products.length} products</>}
        </p>
      )}
    </section>
  );
}
