import type { ChatResponse, GraphData, NodeDetail, OrderJourney } from "./types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number, // 0 means the server could not be reached at all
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
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // body was not JSON; keep the generic message
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  graph: () => request<GraphData>("/api/graph"),
  node: (id: string) => request<NodeDetail>(`/api/node/${encodeURIComponent(id)}`),
  journey: (orderId: string) => request<OrderJourney>(`/api/order/${encodeURIComponent(orderId)}/journey`),
  chat: (body: { query: string; session_id: string; context?: string | null }) =>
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
