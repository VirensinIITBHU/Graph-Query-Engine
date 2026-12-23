"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState, useSyncExternalStore, type PointerEvent } from "react";
import type { GraphData, GraphLink, GraphNode } from "@/lib/types";
import {
  type Box,
  frameOf,
  isDrag,
  HIGHLIGHT_COLOR,
  isHighlightedLink,
  nodeAt,
  nodeColor,
  nodeRadius,
  nodeSize,
  nodeTitle,
  overlapsAny,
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

// Changes with browser zoom, and when the window moves to a screen with another scale.
const getPixelRatio = () => window.devicePixelRatio;
function onPixelRatioChange(notify: () => void) {
  let query: MediaQueryList;
  const watch = () => {
    query = window.matchMedia(`(resolution: ${getPixelRatio()}dppx)`);
    query.addEventListener("change", changed, { once: true });
  };
  const changed = () => {
    query.removeEventListener("change", changed);
    watch();
    notify();
  };
  watch();
  window.addEventListener("resize", changed);
  return () => {
    query.removeEventListener("change", changed);
    window.removeEventListener("resize", changed);
  };
}

export default function GraphCanvas({ data, highlighted, selectedId, mode, onSelect }: Props) {
  const fgRef = useRef<GraphHandle>(null);

  const boxRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const pixelRatio = useSyncExternalStore(onPixelRatioChange, getPixelRatio, () => 1);

  // In 2D, write names under the records that matter, and under all of them when there are few.
  const isImportant = (n: GraphNode) => highlighted.has(n.id) || n.id === selectedId;
  // Names drawn in the current frame. One that would cover another is left out until there is room (zoom in).
  const drawnLabels = useRef(new Map<string, Box>());
  const wantsLabel = (n: GraphNode, scale: number) =>
    isImportant(n) || (data.nodes.length <= MANY_NODES && scale > 1);

  // The library drops a click if the mouse moves even 1px while pressed, so it is not told about tiny moves.
  const pressedAt = useRef<{ x: number; y: number } | null>(null);
  const press = (e: PointerEvent) => {
    pressedAt.current = { x: e.clientX, y: e.clientY };
  };
  const move = (e: PointerEvent) => {
    if (!pressedAt.current) return;
    if (e.buttons !== 0 && !isDrag(pressedAt.current, { x: e.clientX, y: e.clientY })) e.stopPropagation();
    else pressedAt.current = null;
  };
  const release = (e: PointerEvent<HTMLDivElement>) => {
    const start = pressedAt.current;
    pressedAt.current = null;
    const fg = fgRef.current;
    if (mode !== "2d" || !fg || !start || e.button !== 0 || isDrag(start, { x: e.clientX, y: e.clientY })) return;
    // The library reads pixels back from the canvas to find the clicked node. That needs an exact hit, and
    // browsers that protect against tracking scramble those pixels. So 2D clicks are worked out from positions.
    const box = e.currentTarget.getBoundingClientRect();
    const at = fg.screen2GraphCoords(start.x - box.left, start.y - box.top);
    const isDrawn = (n: GraphNode) => drawnLabels.current.has(n.id);
    onSelect(nodeAt(data.nodes as PositionedNode[], at, fg.zoom(), isDrawn)?.id ?? null);
  };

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
  }, [data, highlighted, mode, size.width, size.height, pixelRatio]);

  const drawLabel = (node: ForceNode, ctx: CanvasRenderingContext2D, scale: number) => {
    const n = asNode(node);
    if (!wantsLabel(n, scale)) return;
    const important = isImportant(n);
    const radius = nodeRadius(n);
    const x = node.x ?? 0;
    const y = node.y ?? 0;
    const outline = (color: string, gap: number, width: number) => {
      ctx.beginPath();
      ctx.arc(x, y, radius + gap / scale, 0, 2 * Math.PI);
      ctx.strokeStyle = color;
      ctx.lineWidth = width / scale;
      ctx.stroke();
    };
    if (highlighted.has(n.id)) outline(HIGHLIGHT_COLOR, 0, 1.5);
    if (n.id === selectedId) outline(SELECTED_COLOR, 4, 3);
    ctx.font = `${(important ? 12 : 10) / scale}px sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ctx.fillStyle = important ? "#f1f5f9" : "#94a3b8";
    const text = nodeTitle(n);
    const top = y + radius + 2 / scale;
    const half = ctx.measureText(text).width / 2;
    const box = { left: x - half, right: x + half, top, bottom: top + 13 / scale };
    if (n.id !== selectedId && overlapsAny(box, [...drawnLabels.current.values()])) return;
    drawnLabels.current.set(n.id, box);
    ctx.fillText(text, x, top);
  };

  const common = {
    width: size.width,
    height: size.height,
    graphData: data,
    backgroundColor: "#020617",
    nodeLabel: (n: ForceNode) =>
      asNode(n).name ? `${TYPE_NAMES[asNode(n).label]} · ${asNode(n).name}` : nodeTitle(asNode(n), 60),
    nodeVal: (n: ForceNode) => nodeSize(asNode(n)),
    // 3D has no outlines, so there the selected record is filled instead.
    nodeColor: (n: ForceNode) =>
      mode === "3d" && asNode(n).id === selectedId ? SELECTED_COLOR : nodeColor(asNode(n), highlighted, selectedId),
    linkWidth: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 2 : 0.6),
    linkColor: (l: ForceLink) =>
      isHighlightedLink(asLink(l), highlighted) ? "#ffffff" : "rgba(148,163,184,0.25)",
    linkDirectionalParticles: (l: ForceLink) => (isHighlightedLink(asLink(l), highlighted) ? 3 : 0),
    linkDirectionalParticleColor: () => "#ffffff",
  };

  return (
    <div
      ref={boxRef}
      className="absolute inset-0 overflow-hidden"
      onPointerDownCapture={press}
      onPointerMoveCapture={move}
      onPointerUpCapture={release}
    >
      {size.width === 0 ? null : mode === "2d" ? (
        <ForceGraph2D
          key={pixelRatio} // the library finds the clicked node wrongly if this changes after it starts
          ref={fgRef}
          {...common}
          maxZoom={MAX_ZOOM}
          onNodeClick={() => {}} // only for the hand cursor; `release` does the work
          onRenderFramePre={() => drawnLabels.current.clear()}
          nodeCanvasObject={drawLabel}
          nodeCanvasObjectMode={() => "after"}
        />
      ) : (
        <ForceGraph3D
          ref={fgRef}
          {...common}
          onNodeClick={(n: ForceNode) => onSelect(String(n.id))}
          onBackgroundClick={() => onSelect(null)}
        />
      )}
    </div>
  );
}
