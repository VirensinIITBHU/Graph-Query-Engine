"use client";

import { Box, Layers, Search } from "lucide-react";
import { matchesSearch, NODE_LABELS, TYPE_COLORS, TYPE_NAMES } from "@/lib/graph-utils";
import type { GraphMode } from "./GraphCanvas";
import type { GraphNode } from "@/lib/types";

interface Props {
  mode: GraphMode;
  onMode: (m: GraphMode) => void;
  enabled: Set<string>;
  onToggleLabel: (label: string) => void;
  search: string;
  onSearch: (s: string) => void;
  onSearchPick: (id: string) => void;
  candidates: GraphNode[];
  shown: number;
  total: number;
  focusOn: boolean;
  focusAvailable: boolean;
  onFocus: (on: boolean) => void;
}

export default function GraphToolbar(p: Props) {
  const matches =
    p.search.trim().length > 0
      ? p.candidates.filter((n) => matchesSearch(n, p.search)).slice(0, 8)
      : [];

  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-white/10 bg-slate-950/70 px-3 py-2 text-xs text-slate-300">
      <div className="relative">
        <Search size={13} className="absolute left-2 top-1/2 -translate-y-1/2 text-slate-500" />
        <input
          aria-label="Search records by ID or name"
          value={p.search}
          onChange={(e) => p.onSearch(e.target.value)}
          placeholder="Find an ID or name…"
          className="w-40 rounded-md border border-slate-700 bg-slate-900 py-1 pl-7 pr-2 text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
        />
        {matches.length > 0 && (
          <ul className="absolute left-0 top-full z-30 mt-1 max-h-56 w-72 overflow-auto rounded-md border border-slate-700 bg-slate-900 shadow-lg">
            {matches.map((n) => (
              <li key={n.id}>
                <button
                  onClick={() => {
                    p.onSearchPick(n.id);
                    p.onSearch("");
                  }}
                  className="flex w-full items-center justify-between gap-2 px-2 py-1.5 text-left hover:bg-slate-800"
                >
                  <span className="truncate text-slate-100">{n.name ? `${n.name} (${n.id})` : n.id}</span>
                  <span className="shrink-0 text-slate-400">{TYPE_NAMES[n.label]}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="flex flex-wrap gap-1" role="group" aria-label="Show node types">
        {NODE_LABELS.map((label) => {
          const on = p.enabled.has(label);
          return (
            <button
              key={label}
              aria-pressed={on}
              onClick={() => p.onToggleLabel(label)}
              className={`flex items-center gap-1.5 rounded-full border px-2 py-0.5 transition-opacity ${
                on ? "border-slate-600 text-slate-100" : "border-slate-800 text-slate-600 opacity-60"
              }`}
            >
              <span className="h-2 w-2 rounded-full" style={{ background: TYPE_COLORS[label] }} />
              {TYPE_NAMES[label]}
            </button>
          );
        })}
      </div>

      <div className="ml-auto flex items-center gap-2">
        <span className="tabular-nums text-slate-500">
          {p.shown} of {p.total} records
        </span>
        {p.focusAvailable && (
          <button
            onClick={() => p.onFocus(!p.focusOn)}
            aria-pressed={p.focusOn}
            className={`rounded-md border px-2 py-1 ${
              p.focusOn ? "border-white/60 bg-white/10 text-white" : "border-slate-700 hover:bg-slate-800"
            }`}
          >
            {p.focusOn ? "Show all" : "Focus on answer"}
          </button>
        )}
        <div className="flex overflow-hidden rounded-md border border-slate-700" role="group" aria-label="View mode">
          <button
            aria-pressed={p.mode === "2d"}
            onClick={() => p.onMode("2d")}
            className={`flex items-center gap-1 px-2 py-1 ${p.mode === "2d" ? "bg-slate-700 text-white" : "hover:bg-slate-800"}`}
          >
            <Layers size={13} /> 2D
          </button>
          <button
            aria-pressed={p.mode === "3d"}
            onClick={() => p.onMode("3d")}
            className={`flex items-center gap-1 px-2 py-1 ${p.mode === "3d" ? "bg-slate-700 text-white" : "hover:bg-slate-800"}`}
          >
            <Box size={13} /> 3D
          </button>
        </div>
      </div>
    </div>
  );
}
