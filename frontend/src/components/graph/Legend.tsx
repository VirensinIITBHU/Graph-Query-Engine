import { CANCELLED_COLOR, NODE_LABELS, SELECTED_COLOR, HIGHLIGHT_COLOR, TYPE_COLORS, TYPE_MEANINGS, TYPE_NAMES } from "@/lib/graph-utils";

export default function Legend() {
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
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: HIGHLIGHT_COLOR }} />
          Used in the last answer
        </li>
        <li className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full outline outline-1 outline-offset-2" style={{ background: SELECTED_COLOR, outlineColor: SELECTED_COLOR }} />
          Selected record
        </li>
      </ul>
      <p className="mt-2 text-slate-500">Bigger circle = more influential in the network.</p>
    </div>
  );
}
