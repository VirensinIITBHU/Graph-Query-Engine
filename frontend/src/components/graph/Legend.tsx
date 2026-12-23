import type { GraphMode } from "./GraphCanvas";
import { CANCELLED_COLOR, DEFAULT_COLOR, NODE_LABELS, SELECTED_COLOR, HIGHLIGHT_COLOR, TYPE_COLORS, TYPE_MEANINGS, TYPE_NAMES } from "@/lib/graph-utils";

export default function Legend({ mode }: { mode: GraphMode }) {
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg border border-white/10 bg-slate-950/80 p-3 text-[11px] text-slate-300 backdrop-blur">
      <p className="mb-1.5 font-semibold text-slate-100">Legend</p>
      <ul className="space-y-1">
        {NODE_LABELS.map((label) => (
          <li key={label} className="flex items-center gap-2" title={TYPE_MEANINGS[label]}>
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: TYPE_COLORS[label] }} />
            <span className="text-slate-100">{TYPE_NAMES[label]}</span>
            <span className="text-slate-400">— {TYPE_MEANINGS[label].toLowerCase()}</span>
          </li>
        ))}
        <li className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: CANCELLED_COLOR }} />
          Cancelled invoice, or its cancellation
        </li>
        <li className="flex items-center gap-2">
          <span
            className="h-2.5 w-2.5 rounded-full border"
            style={mode === "2d" ? { borderColor: HIGHLIGHT_COLOR } : { background: DEFAULT_COLOR, borderColor: DEFAULT_COLOR }}
          />
          {mode === "2d" ? "White outline: used in the answer (others are faded)" : "Bright: used in the answer (others are faded)"}
        </li>
        <li className="flex items-center gap-2">
          <span
            className="h-2.5 w-2.5 rounded-full border-2"
            style={{ borderColor: SELECTED_COLOR, background: mode === "3d" ? SELECTED_COLOR : undefined }}
          />
          Yellow: the record you clicked
        </li>
      </ul>
      <p className="mt-2 text-slate-500">Bigger circle = more influential in the network.</p>
    </div>
  );
}
