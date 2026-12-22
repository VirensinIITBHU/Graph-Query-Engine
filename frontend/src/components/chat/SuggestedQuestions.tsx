const QUESTIONS = [
  "Which products are on the most billing documents?",
  "Find sales orders that have a delivery but no billing document.",
  "Trace the full order-to-cash flow for sales order 740543.",
  "What are the top bottleneck sales orders?",
];

export default function SuggestedQuestions({ onPick }: { onPick: (q: string) => void }) {
  return (
    <div className="space-y-2">
      <p className="text-xs text-slate-500">Try one of these:</p>
      {QUESTIONS.map((q) => (
        <button
          key={q}
          onClick={() => onPick(q)}
          className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-sm text-slate-700 hover:border-sky-300 hover:bg-sky-50"
        >
          {q}
        </button>
      ))}
    </div>
  );
}
