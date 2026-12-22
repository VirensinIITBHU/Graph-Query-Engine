"use client";

import dynamic from "next/dynamic";
import { useEffect, useMemo, useRef } from "react";
import type { GraphData, GraphLink, GraphNode } from "@/lib/types";
import {
  frameOf,
  isHighlightedLink,
  nodeColor,
  nodeSize,
} from "@/lib/graph-utils";

// The WebGL/canvas libraries need a browser, so they are loaded client-side only.
const ForceGraph2D = dynamic(() => import("react-force-graph-2d"), { ssr: false });
const ForceGraph3D = dynamic(() => import("react-force-graph-3d"), { ssr: false });

export type GraphMode = "2d" | "3d";

interface Props {
  data: GraphData;
  highlighted: ReadonlySet<string>;
  selectedId: string | null;
  mode: GraphMode;
  onSelect: (id: string | null) => void;
}

type PositionedNode = GraphNode & { x?: number; y?: number; z?: number };

// Shapes the force-graph library passes to its accessor callbacks (it adds layout fields to our objects).
type ForceNode = { id?: string | number; x?: number; y?: number; z?: number; [key: string]: unknown };
type ForceLink = { source?: unknown; target?: unknown; [key: string]: unknown };
const asNode = (n: ForceNode) => n as unknown as GraphNode;
const asLink = (l: ForceLink) => l as unknown as GraphLink;

// The force-graph components expose imperative methods (zoomToFit, cameraPosition) via a ref.
// Their typings are not exported in a usable form here, so the handle is typed loosely.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type GraphHandle = any;

export default function GraphCanvas({ data, highlighted, selectedId, mode, onSelect }: Props) {
  const fgRef = useRef<GraphHandle>(null);

  // Re-frame when a new answer changes the highlighted set, or the view mode changes.
  // Filtering does not re-frame: fitting a single visible node would zoom it to fill the canvas.
  const highlightKey = useMemo(() => [...highlighted].sort().join("|"), [highlighted]);
  useEffect(() => {
    const timer = setTimeout(() => {
      const fg = fgRef.current;
      if (!fg) return;
      const targets = data.nodes.filter((n) => highlighted.has(n.id)) as PositionedNode[];
      if (targets.length === 0) {
        fg.zoomToFit(600, 40);
        return;
      }
      if (mode === "2d") {
        fg.zoomToFit(600, 80, (n: GraphNode) => highlighted.has(n.id));
        return;
      }
      const { cx, cy, cz, spread } = frameOf(targets);
      const distance = Math.max(150, spread * 2.5);
      fg.cameraPosition({ x: cx, y: cy, z: cz + distance }, { x: cx, y: cy, z: cz }, 1200);
    }, 500);
    return () => clearTimeout(timer);
    // `data` is read here but deliberately not a dependency (see the comment above).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [highlightKey, mode]);

  // In 2D, write the record ID under the records the answer used or the user selected.
  const drawLabel = (node: ForceNode, ctx: CanvasRenderingContext2D, scale: number) => {
    const n = asNode(node);
    if (!(highlighted.has(n.id) || n.id === selectedId)) return;
    const radius = Math.sqrt(nodeSize(n)) * 4;
    const x = node.x ?? 0;
    const y = node.y ?? 0;
    ctx.font = `${12 / scale}px sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = "#e2e8f0";
    ctx.fillText(n.id, x, y + radius + 2 / scale);
  };

  const common = {
    graphData: data,
    backgroundColor: "#020617",
    nodeLabel: (n: ForceNode) => `${asNode(n).label} · ${n.id}`,
    nodeVal: (n: ForceNode) => nodeSize(asNode(n)),
    nodeColor: (n: ForceNode) => nodeColor(asNode(n), highlighted, selectedId),
    linkWidth: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 2 : 0.6),
    linkColor: (l: ForceLink) =>
      isHighlightedLink(asLink(l), highlighted) ? "#ef4444" : "rgba(148,163,184,0.25)",
    linkDirectionalParticles: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 3 : 0),
    linkDirectionalParticleColor: () => "#ef4444",
    onNodeClick: (n: ForceNode) => onSelect(String(n.id)),
    onBackgroundClick: () => onSelect(null),
  };

  return (
    <div className="absolute inset-0">
      {mode === "2d" ? (
        <ForceGraph2D
          ref={fgRef}
          {...common}
          nodeCanvasObject={drawLabel}
          nodeCanvasObjectMode={() => "after"}
        />
      ) : (
        <ForceGraph3D ref={fgRef} {...common} />
      )}
    </div>
  );
}
