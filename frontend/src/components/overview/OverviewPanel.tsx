"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { CornerDownRight, Loader2, RotateCw } from "lucide-react";
import { api, describeError } from "@/lib/api";
import { useAppState } from "@/lib/app-context";
import { DROP_AFTER, formatMoney, ordersIn, STAGES, STATUS_LABELS } from "@/lib/orders";
import type { FlowStatus, OrderSummary, Overview } from "@/lib/types";
import OrderJourney from "./OrderJourney";
import StatusPill from "./StatusPill";

const DROP_TEXT: Partial<Record<FlowStatus, string>> = {
  no_delivery: "have no delivery yet",
  not_invoiced: "were never invoiced",
  invoice_cancelled: "had their invoice cancelled",
};

interface Selection {
  label: string;
  statuses: FlowStatus[];
}

const START: Selection = { label: STATUS_LABELS.invoice_cancelled, statuses: ["invoice_cancelled"] };

/** The home screen: how many orders reached each step, where the others stopped, and each order's story. */
export default function OverviewPanel() {
  const { selectedId, selectNode, dataVersion } = useAppState();
  const [data, setData] = useState<{ overview: Overview; orders: OrderSummary[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [selection, setSelection] = useState<Selection>(START);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.overview(), api.orders()])
      .then(([overview, orders]) => {
        if (cancelled) return;
        setData({ overview, orders });
        setError(null);
      })
      .catch((err) => !cancelled && setError(describeError(err)));
    return () => {
      cancelled = true;
    };
  }, [attempt, dataVersion]);

  const listed = useMemo(() => (data ? ordersIn(data.orders, selection.statuses) : []), [data, selection]);

  if (error) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 text-sm text-slate-600">
        <p>{error}</p>
        <button
          onClick={() => {
            setError(null);
            setAttempt((n) => n + 1);
          }}
          className="flex items-center gap-2 rounded-md bg-slate-900 px-3 py-1.5 text-white hover:bg-slate-700"
        >
          <RotateCw size={14} /> Try again
        </button>
      </div>
    );
  }
  if (!data) {
    return (
      <p className="flex h-full items-center justify-center gap-2 text-sm text-slate-500">
        <Loader2 size={16} className="animate-spin" /> Loading the overview…
      </p>
    );
  }

  const { stages, statuses } = data.overview;
  const total = stages.ordered.orders;
  // Show the order that is selected anywhere in the app, or the first one in the list.
  const shownOrder = data.orders.find((o) => o.id === selectedId)?.id ?? listed[0]?.id;
  const isSelected = (s: FlowStatus[]) => s.join() === selection.statuses.join();

  return (
    <div className="flex h-full min-h-0 flex-col overflow-y-auto p-5">
      <h2 className="text-lg font-semibold text-slate-900">
        Of {total} orders, only {stages.valid.orders} still have a valid invoice.
      </h2>
      <p className="mb-4 text-sm text-slate-600">
        {statuses.invoice_cancelled.orders} were invoiced, but those invoices were cancelled later. Click a bar or a
        reason to see its orders.
      </p>

      <ul className="space-y-1">
        {STAGES.map(({ key, label, statuses: included }) => {
          const drop = DROP_AFTER[key];
          return (
            <Fragment key={key}>
              <li>
                <button
                  onClick={() => setSelection({ label, statuses: included })}
                  aria-pressed={isSelected(included)}
                  title={`${label}: ${stages[key].orders} orders, ${formatMoney(stages[key].amount)}`}
                  className={`grid w-full grid-cols-[9rem_1fr_7rem] items-center gap-3 rounded-md px-2 py-1 text-left text-sm hover:bg-slate-100 ${
                    isSelected(included) ? "bg-slate-100" : ""
                  }`}
                >
                  <span className="font-medium text-slate-900">{label}</span>
                  <span className="flex items-center gap-2">
                    <span
                      className="block h-5 min-w-1 rounded-r bg-[#257de0]"
                      style={{ width: `${(stages[key].orders / total) * 90}%` }}
                    />
                    <span className="font-semibold tabular-nums text-slate-900">{stages[key].orders}</span>
                  </span>
                  <span className="text-right text-xs tabular-nums text-slate-500">{formatMoney(stages[key].amount)}</span>
                </button>
              </li>
              {drop && (
                <li className="pl-[10.25rem]">
                  <button
                    onClick={() => setSelection({ label: STATUS_LABELS[drop], statuses: [drop] })}
                    aria-pressed={isSelected([drop])}
                    className={`flex items-center gap-1.5 rounded px-2 py-0.5 text-xs hover:bg-slate-100 ${
                      isSelected([drop]) ? "bg-slate-100 font-semibold text-slate-900" : "text-slate-600"
                    }`}
                  >
                    <CornerDownRight size={12} aria-hidden /> {statuses[drop].orders} {DROP_TEXT[drop]}
                  </button>
                </li>
              )}
            </Fragment>
          );
        })}
      </ul>

      <div className="mt-5 grid min-h-72 flex-1 grid-cols-2 gap-5 border-t border-slate-200 pt-4">
        <section className="flex min-h-0 flex-col" aria-label="Orders">
          <h3 className="mb-2 text-sm font-semibold text-slate-900">
            {selection.label} <span className="font-normal text-slate-500">({listed.length} orders)</span>
          </h3>
          <ul className="min-h-0 flex-1 basis-60 overflow-y-auto">
            {listed.map((o) => (
              <li key={o.id}>
                <button
                  onClick={() => selectNode(o.id)}
                  aria-pressed={o.id === shownOrder}
                  className={`flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-left text-sm hover:bg-slate-100 ${
                    o.id === shownOrder ? "bg-sky-50" : ""
                  }`}
                >
                  <span className="font-mono text-slate-900">{o.id}</span>
                  <span className="min-w-0 flex-1 truncate text-slate-600">{o.customer}</span>
                  {selection.statuses.length > 1 && <StatusPill status={o.status} />}
                  <span className="shrink-0 tabular-nums text-slate-700">{formatMoney(o.amount)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
        <div className="min-h-0 overflow-y-auto border-l border-slate-200 pl-5">
          {shownOrder && <OrderJourney key={`${shownOrder}-${dataVersion}`} orderId={shownOrder} />}
        </div>
      </div>
    </div>
  );
}
