// The words and rules for how far an order got. Used by the overview, the replay and the answer tables.
import type { EventKind, FlowStatus, JourneyEvent, OrderSummary, StageKey } from "./types";

export const STATUS_LABELS: Record<FlowStatus, string> = {
  no_delivery: "No delivery yet",
  not_invoiced: "Never invoiced",
  invoice_cancelled: "Invoice cancelled",
  invoiced: "Valid invoice",
};

export const STAGES: { key: StageKey; label: string; statuses: FlowStatus[] }[] = [
  { key: "ordered", label: "Ordered", statuses: ["no_delivery", "not_invoiced", "invoice_cancelled", "invoiced"] },
  { key: "delivery", label: "Delivery created", statuses: ["not_invoiced", "invoice_cancelled", "invoiced"] },
  { key: "invoice", label: "Invoiced", statuses: ["invoice_cancelled", "invoiced"] },
  { key: "valid", label: "Invoice still valid", statuses: ["invoiced"] },
];

/** What went wrong between one stage and the next. */
export const DROP_AFTER: Partial<Record<StageKey, FlowStatus>> = {
  ordered: "no_delivery",
  delivery: "not_invoiced",
  invoice: "invoice_cancelled",
};

export function ordersIn(orders: OrderSummary[], statuses: FlowStatus[]): OrderSummary[] {
  return orders.filter((o) => statuses.includes(o.status));
}

export const EVENT_TEXT: Record<EventKind, { title: string; detail: string }> = {
  ordered: { title: "Order placed", detail: "Order" },
  delivery_created: { title: "Delivery created", detail: "Delivery" },
  goods_issued: { title: "Goods left the warehouse", detail: "Delivery" },
  invoiced: { title: "Invoice created", detail: "Invoice" },
  posted: { title: "Entered in the accounts", detail: "Journal entry" },
  invoice_cancelled: { title: "Invoice cancelled", detail: "Cancellation" },
};

/** Whole days between two events, or null when a date is missing. */
export function daysBetween(a: JourneyEvent, b: JourneyEvent): number | null {
  if (!a.date || !b.date) return null;
  return Math.round((Date.parse(b.date) - Date.parse(a.date)) / 86_400_000);
}

/** The next replay position; stays on the last event. */
export function nextStep(step: number, count: number): number {
  return Math.min(step + 1, Math.max(count - 1, 0));
}

export function formatDate(date: string | null): string {
  if (!date) return "Date unknown";
  return new Date(`${date}T00:00:00Z`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function formatMoney(amount: number): string {
  return `₹${amount.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

/** "customerName" -> "Customer name" */
export function columnTitle(key: string): string {
  const words = key.replace(/_/g, " ").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return value.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const text = String(value);
  return STATUS_LABELS[text as FlowStatus] ?? text;
}
