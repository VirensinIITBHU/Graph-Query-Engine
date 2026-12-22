import type { GraphData, GraphLink, GraphNode, NodeLabel } from "./types";

export const NODE_LABELS: NodeLabel[] = [
  "Customer",
  "Product",
  "SalesOrder",
  "Delivery",
  "BillingDocument",
  "JournalEntry",
];

export const TYPE_COLORS: Record<NodeLabel, string> = {
  Customer: "#14b8a6",
  Product: "#ec4899",
  SalesOrder: "#3b82f6",
  Delivery: "#10b981",
  BillingDocument: "#f59e0b",
  JournalEntry: "#8b5cf6",
};

export const HIGHLIGHT_COLOR = "#ef4444";
export const SELECTED_COLOR = "#ffffff";
export const DEFAULT_COLOR = "#64748b";

/** Colour of a node: selected beats highlighted, which beats its type colour. */
export function nodeColor(
  node: GraphNode,
  highlighted: ReadonlySet<string>,
  selectedId: string | null,
): string {
  if (node.id === selectedId) return SELECTED_COLOR;
  if (highlighted.has(node.id)) return HIGHLIGHT_COLOR;
  return TYPE_COLORS[node.label] ?? DEFAULT_COLOR;
}

/** Size from PageRank, capped so the most influential nodes stay readable. Radius grows with the square root. */
export function nodeSize(node: GraphNode): number {
  return Math.min(1 + 20 * (node.pagerank_score ?? 0), 25);
}

/** Force-graph replaces link endpoints with node objects after layout; this gets the ID either way. */
export function endpointId(end: string | { id?: string | number }): string {
  return typeof end === "object" && end !== null ? String(end.id) : String(end);
}

export function isHighlightedLink(link: GraphLink, highlighted: ReadonlySet<string>): boolean {
  return highlighted.has(endpointId(link.source)) && highlighted.has(endpointId(link.target));
}

/** Keep nodes whose type is enabled and whose ID matches the search text; keep links between kept nodes. */
export function filterGraph(data: GraphData, enabledLabels: ReadonlySet<string>, search: string): GraphData {
  const query = search.trim().toLowerCase();
  const nodes = data.nodes.filter(
    (n) => enabledLabels.has(n.label) && (query === "" || n.id.toLowerCase().includes(query)),
  );
  const kept = new Set(nodes.map((n) => n.id));
  const links = data.links.filter(
    (l) => kept.has(endpointId(l.source)) && kept.has(endpointId(l.target)),
  );
  return { nodes, links };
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

/** Plain-English meaning of each record type, shown in the legend and the details card. */
export const TYPE_MEANINGS: Record<NodeLabel, string> = {
  Customer: "Customer who placed the order",
  Product: "Product on an order or invoice",
  SalesOrder: "Order placed by a customer",
  Delivery: "Shipment that sends the goods",
  BillingDocument: "Invoice for a delivery",
  JournalEntry: "Accounting entry for an invoice",
};
