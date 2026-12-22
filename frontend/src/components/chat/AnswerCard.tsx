"use client";

import { useState } from "react";
import { BadgeCheck, Check, Copy, Network, Sparkles } from "lucide-react";
import type { ChatResponse } from "@/lib/types";
import { useAppState } from "@/lib/app-context";
import { columnTitle, formatCell } from "@/lib/orders";
import AnswerChart from "./AnswerChart";

/** Shows how an answer was produced: the query, how many rows it used, and whether it was cut short. */
export default function AnswerCard({ answer }: { answer: ChatResponse }) {
  const { showInGraph, highlightedIds, tab } = useAppState();
  const [copied, setCopied] = useState(false);
  const nodeIds = answer.nodes.map((n) => n.id);
  const isShowing = tab === "network" && nodeIds.length > 0 && nodeIds.every((id) => highlightedIds.includes(id));

  const copy = async () => {
    if (!answer.cypher) return;
    await navigator.clipboard.writeText(answer.cypher);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="mt-2 space-y-2 text-xs">
      {answer.chart && <AnswerChart chart={answer.chart} />}
      <div className="flex flex-wrap items-center gap-2 text-slate-500">
        {answer.source === "verified" && (
          <span
            className="flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-800"
            title="Answered with a query that was written and tested by hand"
          >
            <BadgeCheck size={12} /> Verified query
          </span>
        )}
        {answer.source === "ai_written" && (
          <span
            className="flex items-center gap-1 rounded bg-violet-100 px-1.5 py-0.5 text-violet-800"
            title="The AI wrote this query for your question. Check it under “How I got this”."
          >
            <Sparkles size={12} /> AI-written query
          </span>
        )}
        {answer.row_count !== null && (
          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">
            {answer.row_count} {answer.row_count === 1 ? "row" : "rows"}
          </span>
        )}
        {answer.truncated && (
          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800" title="The query hit its row limit">
            partial result
          </span>
        )}
        <span>{answer.latency}</span>
        {nodeIds.length > 0 && (
          <button
            onClick={() => showInGraph(nodeIds)}
            disabled={isShowing}
            className="ml-auto flex items-center gap-1 rounded px-1.5 py-0.5 text-sky-700 hover:bg-sky-50 disabled:text-slate-400"
          >
            <Network size={12} /> {isShowing ? "Shown in graph" : `Show ${nodeIds.length} in graph`}
          </button>
        )}
      </div>

      {answer.table && answer.table.rows.length > 1 && (
        <details className="rounded-md border border-slate-200 bg-white">
          <summary className="cursor-pointer select-none px-2 py-1.5 font-medium text-slate-600">
            See all {answer.table.rows.length} rows
          </summary>
          <div className="max-h-64 overflow-auto border-t border-slate-200">
            <table className="w-full text-left">
              <thead className="sticky top-0 bg-slate-50">
                <tr>
                  {answer.table.columns.map((c) => (
                    <th key={c} className="whitespace-nowrap px-2 py-1 font-semibold text-slate-700">{columnTitle(c)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {answer.table.rows.map((row, i) => (
                  <tr key={i} className="border-t border-slate-100">
                    {row.map((cell, j) => (
                      <td key={j} className={`whitespace-nowrap px-2 py-1 ${typeof cell === "number" ? "text-right tabular-nums" : ""}`}>
                        {formatCell(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      {answer.cypher && (
        <details className="rounded-md border border-slate-200 bg-slate-50">
          <summary className="cursor-pointer select-none px-2 py-1.5 font-medium text-slate-600">
            How I got this
          </summary>
          <div className="relative border-t border-slate-200">
            <button
              onClick={copy}
              aria-label="Copy query"
              className="absolute right-1.5 top-1.5 rounded bg-white p-1 text-slate-500 shadow-sm hover:text-slate-800"
            >
              {copied ? <Check size={12} /> : <Copy size={12} />}
            </button>
            <pre className="overflow-x-auto whitespace-pre-wrap p-2 font-mono text-[11px] leading-relaxed text-slate-700">
              {answer.cypher}
            </pre>
          </div>
          <p className="border-t border-slate-200 px-2 py-1.5 text-slate-500">
            This query ran read-only against the graph.
            {answer.checked && " Every ID and number in the answer was checked against the rows it returned."}
          </p>
        </details>
      )}
    </div>
  );
}
