"use client";

import { useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { api, describeError } from "@/lib/api";
import { TYPE_COLORS, TYPE_MEANINGS, TYPE_NAMES } from "@/lib/graph-utils";
import { columnTitle } from "@/lib/orders";
import OrderJourney from "@/components/overview/OrderJourney";
import type { NodeDetail, NodeLabel } from "@/lib/types";

interface Props {
  id: string;
  onClose: () => void;
  onOpen: (id: string) => void;
}

const HIDDEN_PROPERTIES = new Set(["id", "name"]);

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(3);
  return String(value);
}

export default function NodeDetailPanel({ id, onClose, onOpen }: Props) {
  const [detail, setDetail] = useState<NodeDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .node(id)
      .then((d) => !cancelled && setDetail(d))
      .catch((err) => !cancelled && setError(describeError(err)));
    return () => {
      cancelled = true;
    };
  }, [id]);

  return (
    <aside
      aria-label="Node details"
      className="absolute right-3 top-3 z-20 flex max-h-[calc(100%-1.5rem)] w-72 flex-col overflow-hidden rounded-xl border border-white/10 bg-slate-950/95 text-xs text-slate-300 shadow-2xl backdrop-blur"
    >
      <div className="flex items-start justify-between gap-2 border-b border-white/10 px-3 py-2">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wide text-slate-400">
            <span
              className="h-2 w-2 rounded-full"
              style={{ background: detail ? TYPE_COLORS[detail.label as NodeLabel] ?? "#64748b" : "#64748b" }}
            />
            {detail ? TYPE_NAMES[detail.label as NodeLabel] ?? detail.label : "Record"}
          </p>
          {detail?.name && <p className="text-sm font-medium text-slate-100">{detail.name}</p>}
          <p className={`truncate font-mono ${detail?.name ? "text-xs text-slate-400" : "text-sm text-slate-100"}`}>{id}</p>
          {detail && TYPE_MEANINGS[detail.label as NodeLabel] && (
            <p className="mt-0.5 text-[11px] text-slate-400">{TYPE_MEANINGS[detail.label as NodeLabel]}</p>
          )}
        </div>
        <button onClick={onClose} aria-label="Close node details" className="rounded p-1 hover:bg-slate-800">
          <X size={14} />
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-auto px-3 py-2">
        {!detail && !error && (
          <p className="flex items-center gap-2 py-4 text-slate-400">
            <Loader2 size={14} className="animate-spin" /> Loading…
          </p>
        )}
        {error && <p className="py-2 text-amber-300">{error}</p>}
        {detail && detail.label === "SalesOrder" && (
          <section className="mb-4 rounded-lg bg-white p-3">
            <OrderJourney orderId={id} />
          </section>
        )}
        {detail && (
          <>
            <section className="mb-3">
              <h3 className="mb-1 font-semibold text-slate-100">Place in the network</h3>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1">
                <dt className="text-slate-400">Influence (PageRank)</dt>
                <dd>{formatValue(detail.analytics.pagerank_score)}</dd>
                <dt className="text-slate-400">Connections</dt>
                <dd>{formatValue(detail.analytics.degree_centrality)}</dd>
                <dt className="text-slate-400">Cluster</dt>
                <dd>{formatValue(detail.analytics.community_id)}</dd>
              </dl>
            </section>

            <section className="mb-3">
              <h3 className="mb-1 font-semibold text-slate-100">Details</h3>
              <dl className="space-y-1">
                {Object.entries(detail.properties)
                  .filter(([k, v]) => !HIDDEN_PROPERTIES.has(k) && v !== null && v !== "")
                  .slice(0, 14)
                  .map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-2">
                      <dt className="truncate text-slate-400">{columnTitle(k)}</dt>
                      <dd className="truncate text-right text-slate-200">{formatValue(v)}</dd>
                    </div>
                  ))}
              </dl>
            </section>

            <section>
              <h3 className="mb-1 font-semibold text-slate-100">
                Connected to ({detail.neighbours.length})
              </h3>
              <ul className="space-y-1">
                {detail.neighbours.map((n, i) => (
                  <li key={`${n.id}-${n.relationship}-${i}`}>
                    <button
                      onClick={() => onOpen(n.id)}
                      className="flex w-full items-center justify-between gap-2 rounded px-1.5 py-1 text-left hover:bg-slate-800"
                    >
                      <span className={`truncate text-slate-100 ${n.name ? "" : "font-mono"}`} title={n.id}>{n.name ?? n.id}</span>
                      <span className="shrink-0 text-[10px] text-slate-400">
                        {n.relationship === "CANCELS"
                          ? n.direction === "in" ? "Cancelled by" : "Cancels"
                          : TYPE_NAMES[n.label as NodeLabel] ?? n.label}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          </>
        )}
      </div>
    </aside>
  );
}
