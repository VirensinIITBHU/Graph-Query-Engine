import { readEvents } from "./sse";
import type {
  AnswerStep,
  ChatResponse,
  GraphData,
  ImportResult,
  ImportTable,
  NodeDetail,
  OrderJourney,
  OrderSummary,
  Overview,
} from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number, // 0 means the server could not be reached at all
    readonly problems: string[] = [], // what to fix, when the server lists it
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("Cannot reach the backend. Is it running?", 0);
  }

  if (!res.ok) {
    let detail = `Request failed (HTTP ${res.status}).`;
    let problems: string[] = [];
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
      if (typeof body?.detail?.message === "string") {
        detail = body.detail.message;
        problems = body.detail.problems ?? [];
      }
    } catch {
      // body was not JSON; keep the generic message
    }
    throw new ApiError(detail, res.status, problems);
  }
  return (await res.json()) as T;
}

interface ChatBody {
  query: string;
  session_id: string;
  context?: string | null;
}

/** Asks a question and reports each step while the answer is prepared. */
async function chatStream(body: ChatBody, onStep: (step: AnswerStep) => void): Promise<ChatResponse> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the backend. Is it running?", 0);
  }
  // An older backend, or a proxy that cannot stream: ask the plain endpoint instead.
  if (!res.ok || !res.body) return api.chat(body);

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      const { events, rest } = readEvents(buffer + value);
      buffer = rest;
      for (const { name, data } of events) {
        if (name === "step") onStep((data as { step: AnswerStep }).step);
        if (name === "answer") return data as ChatResponse;
        if (name === "error") {
          const { detail, status } = data as { detail: string; status: number };
          throw new ApiError(detail, status);
        }
      }
    }
  } catch (err) {
    if (err instanceof ApiError) throw err;
  }
  throw new ApiError("The connection was lost before the answer arrived. Please ask again.", -1);
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  graph: () => request<GraphData>("/api/graph"),
  node: (id: string) => request<NodeDetail>(`/api/node/${encodeURIComponent(id)}`),
  journey: (orderId: string) => request<OrderJourney>(`/api/order/${encodeURIComponent(orderId)}/journey`),
  overview: () => request<Overview>("/api/overview"),
  orders: () => request<OrderSummary[]>("/api/orders"),
  revision: () => request<{ revision: string }>("/api/revision"),
  importTables: () => request<{ key_required: boolean; tables: ImportTable[] }>("/api/import/tables"),
  importData: (body: Blob, type: string, options: { table: string; dryRun: boolean; key: string }) => {
    const params = new URLSearchParams({ dry_run: String(options.dryRun) });
    if (options.table) params.set("table", options.table);
    const headers: Record<string, string> = { "Content-Type": type };
    if (options.key) headers["X-Import-Key"] = options.key;
    return request<ImportResult>(`/api/import?${params}`, { method: "POST", body, headers });
  },
  chatStream,
  chat: (body: ChatBody) =>
    request<ChatResponse>("/api/chat", { method: "POST", body: JSON.stringify(body) }),
};

/** A short, human message for any failed request. */
export function describeError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 0) return "The backend is not reachable. Start it and try again.";
    if (err.status === 429) return "The AI model has reached its request limit. Please try again later.";
    return err.message;
  }
  return "Something unexpected went wrong.";
}
