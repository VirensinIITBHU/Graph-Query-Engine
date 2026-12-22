"use client";

import { ListChecks, Network } from "lucide-react";
import { useAppState } from "@/lib/app-context";
import type { Tab } from "@/lib/app-state";
import GraphPanel from "./graph/GraphPanel";
import OverviewPanel from "./overview/OverviewPanel";

const TABS: { id: Tab; label: string; icon: typeof Network }[] = [
  { id: "overview", label: "Overview", icon: ListChecks },
  { id: "network", label: "Network", icon: Network },
];

export default function MainPanel() {
  const { tab, openTab } = useAppState();
  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
      <div role="tablist" aria-label="View" className="flex gap-1 border-b border-slate-200 px-3 pt-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            id={`tab-${id}`}
            role="tab"
            aria-selected={tab === id}
            aria-controls="main-view"
            onClick={() => openTab(id)}
            className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium ${
              tab === id ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            <Icon size={15} /> {label}
          </button>
        ))}
      </div>
      <div id="main-view" role="tabpanel" aria-labelledby={`tab-${tab}`} className="min-h-0 flex-1">
        {tab === "overview" ? <OverviewPanel /> : <GraphPanel />}
      </div>
    </div>
  );
}
