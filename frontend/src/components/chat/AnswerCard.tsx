"use client";

import { useState } from "react";
import { Check, Copy, Network } from "lucide-react";
import type { ChatResponse } from "@/lib/types";
import { useAppState } from "@/lib/app-context";

/** Shows how an answer was produced: the query, how many rows it used, and whether it was cut short. */
export default function AnswerCard({ answer }: { answer: ChatResponse }) {
  const { highlight, highlightedIds } = useAppState();
  const [copied, setCopied] = useState(false);
  const nodeIds = answer.nodes.map((n) => n.id);
  const isShowing = nodeIds.length > 0 && nodeIds.every((id) => highlightedIds.includes(id));

  const copy = async () => {
    if (!answer.cypher) return;
    await navigator.clipboard.writeText(answer.cypher);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="mt-2 space-y-2 text-xs">
      <div className="flex flex-wrap items-center gap-2 text-slate-500">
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
            onClick={() => highlight(nodeIds)}
            disabled={isShowing}
            className="ml-auto flex items-center gap-1 rounded px-1.5 py-0.5 text-sky-700 hover:bg-sky-50 disabled:text-slate-400"
          >
            <Network size={12} /> {isShowing ? "Shown in graph" : `Show ${nodeIds.length} in graph`}
          </button>
        )}
      </div>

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
            This query ran read-only against the graph. The answer above uses only the rows it returned.
          </p>
        </details>
      )}
    </div>
  );
}
