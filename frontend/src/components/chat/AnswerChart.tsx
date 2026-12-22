import { columnTitle, formatCell } from "@/lib/orders";
import type { AnswerChart as Chart } from "@/lib/types";

/** Bars drawn from the query's rows. Labels sit above the bars, so long names fit in the narrow chat. */
export default function AnswerChart({ chart }: { chart: Chart }) {
  const max = Math.max(...chart.points.map((p) => p.value), 0);
  return (
    <figure className="rounded-md border border-slate-200 bg-white p-2.5">
      <figcaption className="mb-2 text-xs font-semibold text-slate-800">
        {columnTitle(chart.y)} by {columnTitle(chart.x).toLowerCase()}
      </figcaption>
      <ul className="space-y-1.5">
        {chart.points.map((p, i) => (
          <li
            key={`${p.label}-${i}`}
            title={`${formatCell(p.label)}: ${formatCell(p.value)}`}
            className="group rounded px-1 hover:bg-slate-50"
          >
            <p className="truncate text-[11px] text-slate-600">{formatCell(p.label)}</p>
            <div className="flex items-center gap-1.5">
              <span
                className="block h-3 min-w-0.5 rounded-r bg-[#257de0] group-hover:bg-[#1c62b3]"
                style={{ width: `${max > 0 ? (p.value / max) * 80 : 0}%` }}
              />
              <span className="text-[11px] font-medium tabular-nums text-slate-800">{formatCell(p.value)}</span>
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}
