"use client";

import { useState } from "react";
import { BookOpen } from "lucide-react";
import GuideModal from "./guide/GuideModal";

export default function Header() {
  const [guideOpen, setGuideOpen] = useState(false);
  return (
    <header className="mb-3 flex items-center justify-between">
      <div>
        <h1 className="text-xl font-bold text-slate-800">Supply Chain Context Graph</h1>
        <p className="text-xs text-slate-500">Ask questions about orders, deliveries, billing and payments in plain English.</p>
      </div>
      <button
        onClick={() => setGuideOpen(true)}
        className="flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50"
      >
        <BookOpen size={15} /> Guide
      </button>
      <GuideModal open={guideOpen} onClose={() => setGuideOpen(false)} />
    </header>
  );
}
