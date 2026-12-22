"use client";

import { useEffect } from "react";
import { X } from "lucide-react";

interface Props {
  open: boolean;
  onClose: () => void;
}

export default function GuideModal({ open, onClose }: Props) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="guide-title"
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h2 id="guide-title" className="text-lg font-semibold text-slate-900">User guide</h2>
          <button onClick={onClose} aria-label="Close guide" className="rounded p-1 text-slate-500 hover:bg-slate-100">
            <X size={18} />
          </button>
        </div>

        <div className="space-y-6 overflow-y-auto px-5 py-4 text-sm leading-relaxed text-slate-700">
          <section>
            <h3 className="mb-1 font-semibold text-slate-900">What this is</h3>
            <p>
              It answers questions about a sales dataset: customers, sales orders, deliveries, billing documents,
              journal entries and products. The data is stored as a graph, so a question like “was this order
              billed?” becomes a walk along the links. Type a question in plain English; the app writes a
              read-only database query, runs it, and explains the result.
            </p>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">The order-to-cash chain</h3>
            <p className="mb-2">Each order moves through the same steps. Sales order 740543 is a real example:</p>
            <ol className="ml-5 list-decimal space-y-1">
              <li>Customer <code>320000082</code> places sales order <code>740543</code>.</li>
              <li>The goods ship as delivery <code>80754575</code>.</li>
              <li>The delivery is invoiced as billing document <code>90628265</code> (net amount 245.9).</li>
              <li>The invoice is posted to accounting as journal entry <code>9400123662</code>.</li>
            </ol>
            <p className="mt-2">A broken flow is any step that never happened, e.g. delivered but never billed.</p>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Questions to try</h3>
            <p className="mb-2">These were checked against the data. Your answers should match:</p>
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-300">
                  <th className="py-1.5 pr-3">Question</th>
                  <th className="py-1.5">Expected result</th>
                </tr>
              </thead>
              <tbody className="align-top">
                {[
                  ["How many sales orders are there?", "100"],
                  ["How many sales orders did customer 320000083 place?", "72"],
                  ["Find sales orders that have a delivery but no billing document.", "3 orders: 740506, 740507, 740508"],
                  ["Which products are on the most billing documents?", "S8907367039280 and S8907367008620, 22 each (a tie)"],
                  ["Trace the full order-to-cash flow for sales order 740543.", "Delivery 80754575, billing 90628265, journal 9400123662"],
                  ["And what was its billing document amount?", "245.9 (a follow-up: it remembers the last order)"],
                  ["Write a poem about supply chains.", "Refused: only dataset questions are answered"],
                ].map(([q, a]) => (
                  <tr key={q} className="border-b border-slate-100">
                    <td className="py-1.5 pr-3">{q}</td>
                    <td className="py-1.5 text-slate-600">{a}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Reading the graph</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li>Colour shows the type of record (see the legend, bottom left).</li>
              <li>Red nodes are the ones the last answer used. Click “Show in graph” under an answer to highlight them again.</li>
              <li>Click any node to open its details: its properties and everything it is connected to.</li>
              <li>Bigger circles are more influential in the network (PageRank). Degree shows how connected a node is.</li>
              <li>Use the search box to find an ID, and the type buttons to hide record types.</li>
            </ul>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">“How I got this”</h3>
            <p>
              Under each answer, the query used is shown, with the number of rows it returned. The answer is written
              from those rows only. A “partial result” label means the query reached its row limit, so the list may
              be incomplete.
            </p>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Limits</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li>The language model can misread a question. Check the query under “How I got this”.</li>
              <li>Every question is answered from the stored data only; the app does not know about anything else.</li>
              <li>The whole dataset is one connected network, so “disconnected islands” finds none.</li>
              <li>Follow-up memory lasts for the current browser session and the backend’s running time.</li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
