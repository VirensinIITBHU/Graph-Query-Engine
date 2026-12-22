"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import type { GraphData, GraphLink, GraphNode } from "@/lib/types";
import {
  frameOf,
  isHighlightedLink,
  nodeColor,
  nodeSize,
  nodeTitle,
  SELECTED_COLOR,
  TYPE_NAMES,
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

const MAX_ZOOM = 5; // stops a view of only a few records from blowing them up to fill the screen
const MANY_NODES = 60; // below this, every record is labelled

export default function GraphCanvas({ data, highlighted, selectedId, mode, onSelect }: Props) {
  const fgRef = useRef<GraphHandle>(null);

  const boxRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  // The library assumes the canvas fills the browser window unless it is told the real size.
  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    const observer = new ResizeObserver(([entry]) =>
      setSize({ width: entry.contentRect.width, height: entry.contentRect.height }),
    );
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  // Fit the view when the shown records, the highlights or the mode change: once early, once when settled.
  useEffect(() => {
    if (size.width === 0) return;
    const fit = () => {
      const fg = fgRef.current;
      if (!fg) return;
      const targets = data.nodes.filter((n) => highlighted.has(n.id)) as PositionedNode[];
      if (mode === "2d") {
        fg.zoomToFit(500, 60);
      } else if (targets.length === 0) {
        fg.zoomToFit(500, 40);
      } else {
        const { cx, cy, cz, spread } = frameOf(targets);
        const distance = Math.max(150, spread * 2.5);
        fg.cameraPosition({ x: cx, y: cy, z: cz + distance }, { x: cx, y: cy, z: cz }, 800);
      }
    };
    const spreadOut = setTimeout(() => {
      fgRef.current?.d3Force("charge")?.strength(data.nodes.length <= MANY_NODES ? -300 : -70);
      fgRef.current?.d3ReheatSimulation();
    }, 50);
    const early = setTimeout(fit, 700);
    const settled = setTimeout(fit, 2500);
    return () => [spreadOut, early, settled].forEach(clearTimeout);
  }, [data, highlighted, mode, size.width, size.height]);

  // In 2D, write names under the records that matter, and under all of them when there are few.
  const labelAll = data.nodes.length <= MANY_NODES;
  const drawLabel = (node: ForceNode, ctx: CanvasRenderingContext2D, scale: number) => {
    const n = asNode(node);
    const important = highlighted.has(n.id) || n.id === selectedId;
    if (!important && !(labelAll && scale > 1)) return;
    const radius = Math.sqrt(nodeSize(n)) * 4;
    const x = node.x ?? 0;
    const y = node.y ?? 0;
    if (n.id === selectedId) {
      ctx.beginPath();
      ctx.arc(x, y, radius + 3 / scale, 0, 2 * Math.PI);
      ctx.strokeStyle = SELECTED_COLOR;
      ctx.lineWidth = 2 / scale;
      ctx.stroke();
    }
    ctx.font = `${(important ? 12 : 10) / scale}px sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = important ? "#f1f5f9" : "#94a3b8";
    ctx.fillText(nodeTitle(n), x, y + radius + 2 / scale);
  };

  const common = {
    width: size.width,
    height: size.height,
    graphData: data,
    backgroundColor: "#020617",
    nodeLabel: (n: ForceNode) =>
      asNode(n).name ? `${TYPE_NAMES[asNode(n).label]} · ${asNode(n).name}` : nodeTitle(asNode(n), 60),
    nodeVal: (n: ForceNode) => nodeSize(asNode(n)),
    nodeColor: (n: ForceNode) => nodeColor(asNode(n), highlighted, selectedId),
    linkWidth: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 2 : 0.6),
    linkColor: (l: ForceLink) =>
      isHighlightedLink(asLink(l), highlighted) ? "#ffffff" : "rgba(148,163,184,0.25)",
    linkDirectionalParticles: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 3 : 0),
    linkDirectionalParticleColor: () => "#ffffff",
    onNodeClick: (n: ForceNode) => onSelect(String(n.id)),
    onBackgroundClick: () => onSelect(null),
  };

  return (
    <div ref={boxRef} className="absolute inset-0 overflow-hidden">
      {size.width === 0 ? null : mode === "2d" ? (
        <ForceGraph2D
          ref={fgRef}
          {...common}
          maxZoom={MAX_ZOOM}
          nodeCanvasObject={drawLabel}
          nodeCanvasObjectMode={() => "after"}
        />
      ) : (
        <ForceGraph3D ref={fgRef} {...common} />
      )}
    </div>
  );
}
