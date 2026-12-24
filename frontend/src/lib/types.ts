// Shapes returned by the backend (backend/app/api).

export type NodeLabel =
  | "Customer"
  | "Product"
  | "SalesOrder"
  | "Delivery"
  | "BillingDocument"
  | "JournalEntry"
  | "Plant";

export interface GraphNode {
  id: string;
  label: NodeLabel;
  name?: string | null;
  status?: string | null; // orders: flow status; billing documents: valid, cancelled or cancellation
  pagerank_score: number | null;
  community_id: number | null;
  degree_centrality: number | null;
}

export interface GraphLink {
  source: string;
  target: string;
  type: string;
}

export interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
}

export interface NodeRef {
  id: string;
  label: string;
}

export interface NodeDetail {
  id: string;
  label: string;
  name: string | null;
  properties: Record<string, unknown>;
  analytics: {
    pagerank_score: number | null;
    degree_centrality: number | null;
    community_id: number | null;
    wcc_component_id: number | null;
  };
  neighbours: {
    relationship: string;
    direction: "in" | "out";
    id: string;
    label: string;
    name: string | null;
  }[];
}

export type ChatErrorCode = "rate_limit" | "internal" | "bad_request" | null;

export interface AnswerChart {
  x: string;
  y: string;
  points: { label: string; value: number }[];
}

export type Cell = string | number | boolean | null;

export interface AnswerTable {
  columns: string[];
  rows: Cell[][];
}

export type AnswerStep = "understanding" | "writing" | "reading" | "answering";

export interface ChatResponse {
  role: string;
  text: string;
  cypher: string | null;
  latency: string;
  nodes: NodeRef[];
  highlighted_nodes: string[];
  row_count: number | null;
  truncated: boolean;
  error_code: ChatErrorCode;
  // Missing on answers saved in the browser by an older version.
  source?: "verified" | "ai_written" | null;
  checked?: boolean;
  chart?: AnswerChart | null;
  table?: AnswerTable | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "agent";
  text: string;
  answer?: ChatResponse;   // present for agent answers that came from the backend
  failed?: boolean;        // true when the request itself failed
}

export interface ChatSession {
  id: string;
  title: string;
  messages: ChatMessage[];
  updatedAt: number;
}

export type FlowStatus = "no_delivery" | "not_invoiced" | "invoice_cancelled" | "invoiced";

export type EventKind =
  | "ordered"
  | "delivery_created"
  | "goods_issued"
  | "invoiced"
  | "posted"
  | "invoice_cancelled";

export interface JourneyEvent {
  kind: EventKind;
  date: string | null; // YYYY-MM-DD
  id: string;
  amount: number | null;
}

export interface OrderJourney {
  order: string;
  amount: number;
  customer: { id: string; name: string };
  products: { id: string; name: string; quantity: number }[];
  flow_status: FlowStatus;
  events: JourneyEvent[];
}

export type StageKey = "ordered" | "delivery" | "invoice" | "valid";

export interface Tally {
  orders: number;
  amount: number;
}

export interface Overview {
  stages: Record<StageKey, Tally>;
  statuses: Record<FlowStatus, Tally>;
  goods_issued: number;
  currency: string;
}

export interface OrderSummary {
  id: string;
  customer: string;
  amount: number;
  status: FlowStatus;
  date: string;
}

export interface ImportTable {
  name: string;
  title: string;
  required: string[];
  columns: string[];
}

export interface ImportResult {
  imported: boolean;
  tables: {
    table: string;
    title: string;
    rows: number;
    new: number;
    updated: number;
    unchanged: number;
    ignored_columns: string[];
    preview: Record<string, unknown>[];
  }[];
  warnings: string[];
}
