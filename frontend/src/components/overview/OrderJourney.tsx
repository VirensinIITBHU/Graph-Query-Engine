"use client";

import { useEffect, useState } from "react";
import { BookCheck, FileText, Loader2, Package, Pause, Play, ReceiptText, Truck, XCircle, type LucideIcon } from "lucide-react";
import { api, describeError } from "@/lib/api";
import { daysBetween, EVENT_TEXT, formatDate, formatMoney, nextStep } from "@/lib/orders";
import type { EventKind, OrderJourney as Journey } from "@/lib/types";
import StatusPill from "./StatusPill";

const ICONS: Record<EventKind, LucideIcon> = {
  ordered: FileText,
  delivery_created: Package,
  goods_issued: Truck,
  invoiced: ReceiptText,
  posted: BookCheck,
  invoice_cancelled: XCircle,
};

const STEP_MS = 1100;

/** What happened to one order, by date, with a replay. Give it a `key` of the order ID. */
export default function OrderJourney({ orderId }: { orderId: string }) {
  const [journey, setJourney] = useState<Journey | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .journey(orderId)
      .then((j) => {
        if (cancelled) return;
        setJourney(j);
        setStep(j.events.length - 1); // start with the whole story visible
      })
      .catch((err) => !cancelled && setError(describeError(err)));
    return () => {
      cancelled = true;
    };
  }, [orderId]);

  const last = (journey?.events.length ?? 1) - 1;
  const running = playing && step < last;

  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => setStep((s) => nextStep(s, last + 1)), STEP_MS);
    return () => clearTimeout(timer);
  }, [running, step, last]);

  if (error) return <p className="text-sm text-amber-700">{error}</p>;
  if (!journey) {
    return (
      <p className="flex items-center gap-2 text-sm text-slate-500">
        <Loader2 size={14} className="animate-spin" /> Loading the order…
      </p>
    );
  }

  const togglePlay = () => {
    if (running) {
      setPlaying(false);
      return;
    }
    if (step >= last) setStep(0);
    setPlaying(true);
  };

  return (
    <section aria-label={`What happened to order ${orderId}`} className="text-slate-700">
      <div className="mb-1 flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold text-slate-900">Order {journey.order}</h3>
        <StatusPill status={journey.flow_status} />
      </div>
      <p className="text-xs text-slate-500">
        {journey.customer.name} · {formatMoney(journey.amount)}
        {journey.products.length > 0 && ` · ${journey.products.length} ${journey.products.length === 1 ? "product" : "products"}`}
      </p>

      {last > 0 && (
        <div className="my-3 flex items-center gap-2">
          <button
            onClick={togglePlay}
            className="flex w-20 items-center justify-center gap-1.5 rounded-md bg-slate-900 px-2 py-1 text-xs font-medium text-white hover:bg-slate-700"
          >
            {running ? <Pause size={12} /> : <Play size={12} />} {running ? "Pause" : "Replay"}
          </button>
          <input
            type="range"
            min={0}
            max={last}
            value={step}
            onChange={(e) => {
              setPlaying(false);
              setStep(Number(e.target.value));
            }}
            aria-label="Step in the order's history"
            aria-valuetext={EVENT_TEXT[journey.events[step].kind].title}
            className="min-w-0 flex-1 accent-slate-900"
          />
        </div>
      )}

      <ol className="mt-2">
        {journey.events.map((event, i) => {
          const Icon = ICONS[event.kind];
          const reached = i <= step;
          const current = i === step;
          const bad = event.kind === "invoice_cancelled";
          const gap = i > 0 ? daysBetween(journey.events[i - 1], event) : null;
          return (
            <li key={`${event.kind}-${event.id}`} className="relative flex gap-3 pb-4 last:pb-0">
              {i < last && (
                <span aria-hidden className="absolute left-[13px] top-7 h-[calc(100%-1.75rem)] w-0.5 bg-slate-200">
                  <span
                    className="block w-full bg-slate-900 transition-[height] duration-700 motion-reduce:transition-none"
                    style={{ height: i < step ? "100%" : "0%" }}
                  />
                </span>
              )}
              <span
                className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full transition-all duration-500 motion-reduce:transition-none ${
                  !reached ? "bg-slate-100 text-slate-400" : bad ? "bg-rose-700 text-white" : "bg-slate-900 text-white"
                } ${current && playing ? "scale-125 motion-reduce:scale-100" : ""}`}
              >
                <Icon size={14} />
              </span>
              <div className={`min-w-0 transition-opacity duration-500 motion-reduce:transition-none ${reached ? "" : "opacity-35"}`}>
                <p className="text-sm font-medium text-slate-900">{EVENT_TEXT[event.kind].title}</p>
                <p className="text-xs text-slate-500">
                  {formatDate(event.date)}
                  {gap !== null && gap > 0 && ` · ${gap} ${gap === 1 ? "day" : "days"} later`}
                </p>
                <p className="text-xs text-slate-500">
                  {EVENT_TEXT[event.kind].detail} <span className="font-mono">{event.id}</span>
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
