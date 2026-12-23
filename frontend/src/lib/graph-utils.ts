import type { GraphData, GraphLink, GraphNode, NodeLabel } from "./types";

export const NODE_LABELS: NodeLabel[] = [
  "Customer",
  "Product",
  "SalesOrder",
  "Delivery",
  "BillingDocument",
  "JournalEntry",
  "Plant",
];

// Order and values come from a palette checked for colour blindness; validate again before changing them.
export const TYPE_COLORS: Record<NodeLabel, string> = {
  Customer: "#338ced",
  Product: "#e76624",
  SalesOrder: "#00a888",
  Delivery: "#d28e05",
  BillingDocument: "#e24d8b",
  JournalEntry: "#0aac23",
  Plant: "#9887ef",
};

/** Cancelled invoices, and the documents that cancelled them, are dimmed: they no longer count. */
export const CANCELLED_COLOR = "#7a2f4f";

/** Outline of records used in the answer, and of the selected one. The dot itself keeps its type colour. */
export const HIGHLIGHT_COLOR = "#ffffff";
export const SELECTED_COLOR = "#fde047";
export const DEFAULT_COLOR = "#64748b";
const FADED = "66"; // 40% opacity, as the last two digits of a hex colour

/** Colour of a node: always its type, faded when an answer is shown and this record is not part of it. */
export function nodeColor(
  node: GraphNode,
  highlighted: ReadonlySet<string>,
  selectedId: string | null,
): string {
  const cancelled = node.status === "cancelled" || node.status === "cancellation";
  const color = cancelled ? CANCELLED_COLOR : TYPE_COLORS[node.label] ?? DEFAULT_COLOR;
  const faded = highlighted.size > 0 && !highlighted.has(node.id) && node.id !== selectedId;
  return faded ? color + FADED : color;
}

/** Size from PageRank, capped so the most influential nodes stay readable. Radius grows with the square root. */
export function nodeSize(node: GraphNode): number {
  return Math.min(1 + 0.5 * (node.pagerank_score ?? 0), 6);
}

/** Force-graph replaces link endpoints with node objects after layout; this gets the ID either way. */
export function endpointId(end: string | { id?: string | number }): string {
  return typeof end === "object" && end !== null ? String(end.id) : String(end);
}

export function isHighlightedLink(link: GraphLink, highlighted: ReadonlySet<string>): boolean {
  return highlighted.has(endpointId(link.source)) && highlighted.has(endpointId(link.target));
}

export function matchesSearch(node: GraphNode, search: string): boolean {
  const query = search.trim().toLowerCase();
  return node.id.toLowerCase().includes(query) || (node.name ?? "").toLowerCase().includes(query);
}

/** Text drawn under a node: its name when it has one, otherwise what it is and its ID. */
export function nodeTitle(node: GraphNode, max = 28): string {
  const text = node.name || `${node.status === "cancellation" ? "Cancellation" : TYPE_NAMES[node.label]} ${node.id}`;
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

/** Keep nodes whose type is enabled and whose ID or name matches the search text; keep links between kept nodes. */
export function filterGraph(data: GraphData, enabledLabels: ReadonlySet<string>, search: string): GraphData {
  const nodes = data.nodes.filter((n) => enabledLabels.has(n.label) && matchesSearch(n, search));
  const kept = new Set(nodes.map((n) => n.id));
  const links = data.links.filter(
    (l) => kept.has(endpointId(l.source)) && kept.has(endpointId(l.target)),
  );
  return { nodes, links };
}

/** Radius of a node's circle in the 2D view, before zoom. */
export function nodeRadius(node: GraphNode): number {
  return Math.sqrt(nodeSize(node)) * 4;
}

const CLICK_MARGIN_PX = 10; // how far beside a circle a click still counts
const CLOSE_PX = 5; // this close to a circle, it wins over a name
const LABEL_HEIGHT_PX = 16;
const LABEL_CHAR_PX = 6.5;

/**
 * The node a click in the 2D view is meant for: the nearest circle, or else the name that was clicked.
 * `at` is in graph coordinates; `scale` is the zoom, so margins stay the same size on screen.
 */
export function nodeAt<T extends GraphNode & { x?: number; y?: number }>(
  nodes: T[],
  at: { x: number; y: number },
  scale: number,
  hasLabel: (node: T) => boolean,
): T | null {
  let circle: T | null = null;
  let label: T | null = null;
  let circleGap = CLICK_MARGIN_PX;
  let labelGap = Infinity;
  for (const n of nodes) {
    if (n.x === undefined || n.y === undefined) continue;
    const dx = Math.abs(at.x - n.x) * scale;
    const below = (at.y - n.y - nodeRadius(n)) * scale;
    const gap = (Math.hypot(at.x - n.x, at.y - n.y) - nodeRadius(n)) * scale;
    if (gap <= circleGap) {
      circle = n;
      circleGap = gap;
    }
    const onLabel = below >= 0 && below <= LABEL_HEIGHT_PX && dx <= (nodeTitle(n).length * LABEL_CHAR_PX) / 2;
    if (onLabel && dx < labelGap && hasLabel(n)) {
      label = n;
      labelGap = dx;
    }
  }
  return circle && circleGap <= CLOSE_PX ? circle : label ?? circle;
}

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export function overlapsAny(box: Box, others: Box[]): boolean {
  return others.some((o) => box.left < o.right && box.right > o.left && box.top < o.bottom && box.bottom > o.top);
}

/** Hands shake: a press that moves less than this many pixels is a click, not a drag. */
export const CLICK_TOLERANCE_PX = 5;

export function isDrag(start: { x: number; y: number }, now: { x: number; y: number }): boolean {
  return Math.hypot(now.x - start.x, now.y - start.y) > CLICK_TOLERANCE_PX;
}

/** Average position and the largest distance from it: used to frame the camera on a set of nodes. */
export function frameOf(
  nodes: { x?: number; y?: number; z?: number }[],
): { cx: number; cy: number; cz: number; spread: number } {
  if (nodes.length === 0) return { cx: 0, cy: 0, cz: 0, spread: 0 };
  let cx = 0, cy = 0, cz = 0;
  for (const n of nodes) {
    cx += n.x ?? 0;
    cy += n.y ?? 0;
    cz += n.z ?? 0;
  }
  cx /= nodes.length;
  cy /= nodes.length;
  cz /= nodes.length;
  let spread = 0;
  for (const n of nodes) {
    spread = Math.max(spread, Math.hypot((n.x ?? 0) - cx, (n.y ?? 0) - cy, (n.z ?? 0) - cz));
  }
  return { cx, cy, cz, spread };
}

/**
 * The records in `focus` plus everything directly linked to them, with the links between those.
 * This is what "focus on answer" shows: the answer's records in context, without the rest of the network.
 */
export function focusSubgraph(data: GraphData, focus: ReadonlySet<string>): GraphData {
  if (focus.size === 0) return data;
  const keep = new Set(focus);
  for (const l of data.links) {
    const a = endpointId(l.source);
    const b = endpointId(l.target);
    if (focus.has(a)) keep.add(b);
    if (focus.has(b)) keep.add(a);
  }
  const nodes = data.nodes.filter((n) => keep.has(n.id));
  const links = data.links.filter((l) => keep.has(endpointId(l.source)) && keep.has(endpointId(l.target)));
  return { nodes, links };
}

/** Everyday names for the record types. */
export const TYPE_NAMES: Record<NodeLabel, string> = {
  Customer: "Customer",
  Product: "Product",
  SalesOrder: "Order",
  Delivery: "Delivery",
  BillingDocument: "Invoice",
  JournalEntry: "Accounting entry",
  Plant: "Plant",
};

/** Plain-English meaning of each record type, shown in the legend and the details card. */
export const TYPE_MEANINGS: Record<NodeLabel, string> = {
  Customer: "Who placed the order",
  Product: "What was ordered",
  SalesOrder: "What a customer asked for",
  Delivery: "Paperwork to send the goods",
  BillingDocument: "Invoice, or the document cancelling one",
  JournalEntry: "The invoice in the accounts",
  Plant: "Warehouse the goods ship from",
};
