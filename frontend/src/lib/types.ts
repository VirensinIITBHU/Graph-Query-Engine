// Shapes returned by the backend (backend/app/api).

export type NodeLabel =
  | "Customer"
  | "Product"
  | "SalesOrder"
  | "Delivery"
  | "BillingDocument"
  | "JournalEntry";

export interface GraphNode {
  id: string;
  label: NodeLabel;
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
  }[];
}

export type ChatErrorCode = "rate_limit" | "internal" | "bad_request" | null;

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

export interface OrderJourney {
  order: string;
  amount: string | null;
  created: string | null;
  steps: { name: "Customer" | "Order" | "Delivery" | "Billing" | "Accounting"; ids: string[] }[];
  products: string[];
  complete: boolean;
  stopped_at: string | null;
}
