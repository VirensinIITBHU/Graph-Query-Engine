"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Loader2, RotateCw } from "lucide-react";
import { api, describeError } from "@/lib/api";
import { useAppState } from "@/lib/app-context";
import { filterGraph, focusSubgraph, NODE_LABELS } from "@/lib/graph-utils";
import type { GraphData } from "@/lib/types";
import GraphCanvas, { type GraphMode } from "./GraphCanvas";
import GraphToolbar from "./GraphToolbar";
import Legend from "./Legend";
import NodeDetailPanel from "./NodeDetailPanel";

export default function GraphPanel() {
  const { highlightedIds, selectedId, selectNode, dataVersion } = useAppState();
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [mode, setMode] = useState<GraphMode>("2d");
  const [enabled, setEnabled] = useState<Set<string>>(() => new Set(NODE_LABELS));
  const [search, setSearch] = useState("");
  const [focusOnAnswer, setFocusOnAnswer] = useState(true);

  useEffect(() => {
    let cancelled = false;
    api
      .graph()
      .then((data) => {
        if (cancelled) return;
        setGraph(data);
        setError(null);
      })
      .catch((err) => !cancelled && setError(describeError(err)));
    return () => {
      cancelled = true;
    };
  }, [attempt, dataVersion]);

  const highlighted = useMemo(() => new Set(highlightedIds), [highlightedIds]);
  const focusing = focusOnAnswer && highlighted.size > 0;

  const visible = useMemo(() => {
    if (!graph) return null;
    const filtered = filterGraph(graph, enabled, search);
    return focusing ? focusSubgraph(filtered, highlighted) : filtered;
  }, [graph, enabled, search, focusing, highlighted]);

  const toggleLabel = (label: string) =>
    setEnabled((prev) => {
      const next = new Set(prev);
      if (next.has(label)) next.delete(label);
      else next.add(label);
      return next;
    });

  return (
    <div className="relative flex h-full min-h-0 flex-col overflow-hidden bg-[#020617]">
      {graph && (
        <GraphToolbar
          mode={mode}
          onMode={setMode}
          enabled={enabled}
          onToggleLabel={toggleLabel}
          search={search}
          onSearch={setSearch}
          shown={visible?.nodes.length ?? 0}
          total={graph.nodes.length}
          focusOn={focusing}
          focusAvailable={highlighted.size > 0}
          onFocus={setFocusOnAnswer}
          onSearchPick={(id) => selectNode(id)}
          candidates={graph.nodes}
        />
      )}

      <div className="relative min-h-0 flex-1">
        {!graph && !error && (
          <div className="absolute inset-0 flex items-center justify-center gap-2 text-sm text-slate-400">
            <Loader2 className="animate-spin" size={18} /> Loading the graph…
          </div>
        )}
        {error && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center">
            <AlertTriangle className="text-amber-400" size={28} />
            <p className="max-w-sm text-sm text-slate-300">{error}</p>
            <button
              onClick={() => {
                setError(null);
                setAttempt((n) => n + 1);
              }}
              className="flex items-center gap-2 rounded-md bg-slate-800 px-3 py-1.5 text-sm text-slate-100 hover:bg-slate-700"
            >
              <RotateCw size={14} /> Try again
            </button>
          </div>
        )}
        {visible && visible.nodes.length > 0 && (
          <GraphCanvas
            data={visible}
            highlighted={highlighted}
            selectedId={selectedId}
            mode={mode}
            onSelect={selectNode}
          />
        )}
        {visible && visible.nodes.length === 0 && (
          <div className="absolute inset-0 flex items-center justify-center text-sm text-slate-400">
            No records match the current filters.
          </div>
        )}
        {focusing && (
          <p className="pointer-events-none absolute left-3 top-3 rounded bg-slate-950/80 px-2 py-1 text-[11px] text-slate-300">
            Showing the answer’s records and what they link to. Use “Show all” in the toolbar to see the full network.
          </p>
        )}

        <Legend mode={mode} />
        {selectedId && (
          <NodeDetailPanel
            key={`${selectedId}-${dataVersion}`}
            id={selectedId}
            onClose={() => selectNode(null)}
            onOpen={selectNode}
          />
        )}
      </div>
    </div>
  );
}
