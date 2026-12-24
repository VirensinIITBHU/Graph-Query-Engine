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
              It shows what happened to a set of sales orders (100 in the sample data), and answers questions about them. The Overview tab shows how
              many orders reached each step and where the others stopped. The chat answers questions in English, Hindi
              or Hinglish. The Network tab is optional: it draws the same records as connected dots.
            </p>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">The life of an order</h3>
            <p className="mb-2">Order 740543 is one of only 3 orders whose invoice is still valid:</p>
            <ol className="ml-5 list-decimal space-y-1">
              <li>2 April 2025: Nguyen-Davis places order <code>740543</code> for ₹245.9.</li>
              <li>7 April: delivery <code>80754575</code> is created. The goods leave the warehouse on 29 April.</li>
              <li>9 May: invoice <code>90628265</code> is created and entered in the accounts.</li>
            </ol>
            <p className="mt-2">
              Most orders end differently: 80 were invoiced and then had that invoice cancelled in July. Click any order
              in the Overview and press Replay to watch its story.
            </p>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Questions to try</h3>
            <p className="mb-2">These were checked against the sample data; adding data changes some results. The wording may vary; the facts should match:</p>
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-300">
                  <th className="py-1.5 pr-3">Question</th>
                  <th className="py-1.5">Expected result</th>
                </tr>
              </thead>
              <tbody className="align-top">
                {[
                  ["Where do orders get stuck?", "80 had their invoice cancelled, 14 have no delivery, 3 were never invoiced; 3 are fine"],
                  ["How many sales orders did customer 320000083 place?", "72"],
                  ["Find orders that have a delivery but were never invoiced.", "740506, 740507 and 740508"],
                  ["What is the total value of all sales orders?", "₹70,878.31"],
                  ["Which products are on the most invoices?", "S8907367039280 and S8907367008620, 11 each (a tie; all 22 invoices were cancelled)"],
                  ["Trace order 740543 from start to finish.", "Delivery 80754575, invoice 90628265 (still valid), accounting entry 9400123662"],
                  ["And what was its invoice amount?", "245.9 (a follow-up: it remembers the order)"],
                  ["कितने ऑर्डर के इनवॉइस रद्द हुए?", "80, answered in Hindi"],
                  ["Trace order 999999", "Told that it is not in the data"],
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
            <h3 className="mb-1 font-semibold text-slate-900">Adding data</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li>Press <strong>Add data</strong> and choose a JSON or CSV file, or paste text. You see a check and a preview before anything is saved.</li>
              <li>A row whose ID already exists updates that record. Files can arrive in any order; links appear once both records are there.</li>
              <li>If one row has a problem, nothing is saved, and you are told which row to fix.</li>
              <li>Open pages pick up new data within about 10 seconds.</li>
            </ul>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Can I trust an answer?</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li><strong>Verified query</strong>: the answer used a query that was written and tested by hand.</li>
              <li><strong>AI-written query</strong>: the AI wrote a new query for your question. Look at it more carefully.</li>
              <li>IDs and numbers in the answer are checked against the rows the query returned. This catches invented figures, not every wrong sentence.</li>
              <li>Charts and “See all rows” come straight from the database, never from the AI’s text.</li>
              <li>“How I got this” shows the exact query.</li>
            </ul>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Reading the network</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li>Each dot is a record and each line is a link. Colour shows the type; see the legend.</li>
              <li>A white outline means used in the last answer; yellow is the record you clicked. Click a dot or its name for details; zoom in to see more names. “Show all” brings back the full network.</li>
              <li>Click a dot for its details, or find a record by ID or name in the search box.</li>
              <li>Bigger circles are more influential in the network.</li>
            </ul>
          </section>

          <section>
            <h3 className="mb-1 font-semibold text-slate-900">Limits</h3>
            <ul className="ml-5 list-disc space-y-1">
              <li>The data shows invoices and cancellations, but no customer payments and no stock levels.</li>
              <li>The AI can misread a question. If an answer looks odd, check the query.</li>
              <li>Follow-up memory is lost when the backend restarts.</li>
              <li>Voice input needs a browser that supports it. Use the EN / हिं button to choose the language.</li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
