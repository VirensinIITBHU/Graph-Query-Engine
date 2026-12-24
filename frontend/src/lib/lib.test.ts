import { describe, expect, it } from "vitest";
import { appReducer, initialAppState } from "./app-state";
import { appendMessage, newSession, parseStoredSessions, titleFrom } from "./chat-sessions";
import { filterGraph, focusSubgraph, frameOf, isDrag, isHighlightedLink, nodeAt, nodeColor, nodeSize, overlapsAny, endpointId, TYPE_COLORS } from "./graph-utils";
import { daysBetween, formatCell, columnTitle, nextStep, ordersIn, STAGES } from "./orders";
import { csvTemplate, curlExample, typeOfFile, typeOfText } from "./imports";
import { readEvents } from "./sse";
import type { GraphData, GraphNode } from "./types";

const node = (id: string, label: GraphNode["label"], pagerank: number | null = 0.1): GraphNode => ({
  id, label, pagerank_score: pagerank, community_id: 1, degree_centrality: 2,
});

describe("app state reducer", () => {
  it("highlights unique ids and clears them", () => {
    const s = appReducer(initialAppState, { type: "highlight", ids: ["a", "a", "b"] });
    expect(s.highlightedIds).toEqual(["a", "b"]);
    expect(appReducer(s, { type: "clearHighlight" }).highlightedIds).toEqual([]);
  });

  it("selects and deselects a node", () => {
    const s = appReducer(initialAppState, { type: "select", id: "740506" });
    expect(s.selectedId).toBe("740506");
    expect(appReducer(s, { type: "select", id: null }).selectedId).toBeNull();
  });

  it("asks views to reload only when the data changes after the first look", () => {
    const first = appReducer(initialAppState, { type: "revision", revision: "a" });
    expect(first.dataVersion).toBe(0);
    expect(appReducer(first, { type: "revision", revision: "a" })).toBe(first);
    expect(appReducer(first, { type: "revision", revision: "b" }).dataVersion).toBe(1);
  });

  it("returns the same state when nothing changes", () => {
    expect(appReducer(initialAppState, { type: "clearHighlight" })).toBe(initialAppState);
    expect(appReducer(initialAppState, { type: "select", id: null })).toBe(initialAppState);
  });
});

describe("tabs", () => {
  it("opens on the overview, and 'show in graph' switches to the network", () => {
    expect(initialAppState.tab).toBe("overview");
    const s = appReducer({ ...initialAppState, selectedId: "1" }, { type: "showInGraph", ids: ["a", "a"] });
    expect(s).toEqual({ ...initialAppState, tab: "network", highlightedIds: ["a"], selectedId: null });
    expect(appReducer(s, { type: "tab", tab: "overview" }).highlightedIds).toEqual(["a"]);
  });
});

describe("orders and replay", () => {
  const event = (date: string | null) => ({ kind: "ordered" as const, date, id: "1", amount: null });

  it("stops the replay on the last event", () => {
    expect(nextStep(0, 3)).toBe(1);
    expect(nextStep(2, 3)).toBe(2);
    expect(nextStep(0, 0)).toBe(0);
  });

  it("counts days between events", () => {
    expect(daysBetween(event("2025-04-03"), event("2025-07-24"))).toBe(112);
    expect(daysBetween(event(null), event("2025-07-24"))).toBeNull();
  });

  it("puts every order in the first stage and only valid invoices in the last", () => {
    const orders = (["no_delivery", "not_invoiced", "invoice_cancelled", "invoiced"] as const).map((status, i) => ({
      id: String(i), customer: "c", amount: 1, status, date: "2025-04-02",
    }));
    expect(STAGES.map((s) => ordersIn(orders, s.statuses).length)).toEqual([4, 3, 2, 1]);
  });

  it("formats cells and column names for people", () => {
    expect(formatCell("invoice_cancelled")).toBe("Invoice cancelled");
    expect(formatCell(null)).toBe("—");
    expect(columnTitle("customerName")).toBe("Customer name");
  });
});

describe("answer stream", () => {
  it("handles events split across chunks", () => {
    const first = readEvents('event: step\ndata: {"step":"reading"}\n\nevent: ans');
    expect(first.events).toEqual([{ name: "step", data: { step: "reading" } }]);
    const second = readEvents(first.rest + 'wer\ndata: {"text":"a\\n\\nb"}\n\n');
    expect(second.events).toEqual([{ name: "answer", data: { text: "a\n\nb" } }]);
    expect(second.rest).toBe("");
  });
});

describe("chat sessions", () => {
  it("names a new chat after its first question", () => {
    const s = newSession(1);
    const next = appendMessage([s], s.id, { id: "m1", role: "user", text: "Find broken flows" }, 2);
    expect(next[0].title).toBe("Find broken flows");
    expect(next[0].messages).toHaveLength(1);
    expect(next[0].updatedAt).toBe(2);
  });

  it("keeps the title when later messages arrive", () => {
    const s = newSession(1);
    let sessions = appendMessage([s], s.id, { id: "m1", role: "user", text: "first" }, 2);
    sessions = appendMessage(sessions, s.id, { id: "m2", role: "user", text: "second" }, 3);
    expect(sessions[0].title).toBe("first");
  });

  it("truncates long titles", () => {
    expect(titleFrom("x".repeat(100)).length).toBe(40);
    expect(titleFrom("  a   b  ")).toBe("a b");
  });

  it("ignores corrupt stored data instead of failing", () => {
    expect(parseStoredSessions("not json")).toEqual([]);
    expect(parseStoredSessions('{"a":1}')).toEqual([]);
    expect(parseStoredSessions('[{"id":"x","title":"t","messages":[]},{"bad":true}]')).toHaveLength(1);
    expect(parseStoredSessions(null)).toEqual([]);
  });
});

describe("graph helpers", () => {
  it("finds the node a click is meant for", () => {
    const at = (x: number, y: number) => nodeAt(placed, { x, y }, 1, (n) => n.id !== "3")?.id ?? null;
    const placed = [
      { ...node("1", "SalesOrder", 0), x: 0, y: 0 },
      { ...node("2", "Delivery", 0), x: 200, y: 0 },
      { ...node("3", "Product", 0), x: 400, y: 0 },
    ];
    expect(at(1, 1)).toBe("1");
    expect(at(212, 0)).toBe("2"); // just beside the circle
    expect(at(220, 12)).toBe("2"); // on its name
    expect(at(420, 12)).toBeNull(); // no name is drawn there
    expect(at(100, 0)).toBeNull();
  });

  it("spots names that would cover each other", () => {
    const box = (left: number, top: number) => ({ left, top, right: left + 50, bottom: top + 12 });
    expect(overlapsAny(box(0, 0), [box(40, 5)])).toBe(true);
    expect(overlapsAny(box(0, 0), [box(60, 0), box(0, 20)])).toBe(false);
  });

  it("treats a shaky press as a click and a real move as a drag", () => {
    expect(isDrag({ x: 100, y: 100 }, { x: 102, y: 101 })).toBe(false);
    expect(isDrag({ x: 100, y: 100 }, { x: 110, y: 100 })).toBe(true);
  });

  const data: GraphData = {
    nodes: [node("1", "SalesOrder"), node("2", "Delivery"), node("3", "Product")],
    links: [
      { source: "1", target: "2", type: "FULFILLS" },
      { source: "2", target: "3", type: "X" },
    ],
  };

  it("keeps every record in its type colour and fades those outside the answer", () => {
    const answer = new Set(["1"]);
    expect(nodeColor(node("1", "SalesOrder"), answer, null)).toBe(TYPE_COLORS.SalesOrder);
    expect(nodeColor(node("2", "Delivery"), answer, "2")).toBe(TYPE_COLORS.Delivery);
    expect(nodeColor(node("3", "Delivery"), answer, "2")).toBe(TYPE_COLORS.Delivery + "66");
    expect(nodeColor(node("3", "Delivery"), new Set(), null)).toBe(TYPE_COLORS.Delivery);
  });

  it("dims cancelled invoices and finds records by name", () => {
    expect(nodeColor({ ...node("9", "BillingDocument"), status: "cancelled" }, new Set(), null)).not.toBe(TYPE_COLORS.BillingDocument);
    const named = { nodes: [{ ...node("9", "Customer"), name: "Nguyen-Davis" }], links: [] };
    expect(filterGraph(named, new Set(["Customer"]), "nguyen").nodes).toHaveLength(1);
  });

  it("caps node size", () => {
    expect(nodeSize(node("1", "SalesOrder", 0))).toBe(1);
    expect(nodeSize(node("1", "SalesOrder", 999))).toBe(6);
  });

  it("reads link endpoints whether they are ids or objects", () => {
    expect(endpointId("5")).toBe("5");
    expect(endpointId({ id: 5 })).toBe("5");
    expect(isHighlightedLink({ source: { id: "1" } as unknown as string, target: "2", type: "t" }, new Set(["1", "2"]))).toBe(true);
  });

  it("filters by type and search, and drops links to removed nodes", () => {
    const out = filterGraph(data, new Set(["SalesOrder", "Delivery"]), "");
    expect(out.nodes.map((n) => n.id)).toEqual(["1", "2"]);
    expect(out.links).toHaveLength(1);
    expect(filterGraph(data, new Set(["SalesOrder", "Delivery", "Product"]), "3").nodes.map((n) => n.id)).toEqual(["3"]);
  });

  it("frames a set of nodes around their centre", () => {
    const f = frameOf([{ x: 0, y: 0, z: 0 }, { x: 10, y: 0, z: 0 }]);
    expect(f.cx).toBe(5);
    expect(f.spread).toBe(5);
    expect(frameOf([])).toEqual({ cx: 0, cy: 0, cz: 0, spread: 0 });
  });
});

describe("focus subgraph", () => {
  const g: GraphData = {
    nodes: [node("o", "SalesOrder"), node("d", "Delivery"), node("b", "BillingDocument"), node("x", "Product")],
    links: [
      { source: "d", target: "o", type: "FULFILLS" },
      { source: "b", target: "d", type: "BILLED_FOR" },
      { source: "x", target: "x2", type: "CONTAINS" },
    ],
  };

  it("keeps the focused records and their direct neighbours only", () => {
    const out = focusSubgraph(g, new Set(["o"]));
    expect(out.nodes.map((n) => n.id).sort()).toEqual(["d", "o"]);
    expect(out.links).toHaveLength(1);
  });

  it("returns everything when nothing is focused", () => {
    expect(focusSubgraph(g, new Set())).toBe(g);
  });
});

describe("adding data", () => {
  it("picks the content type from the file name or the text", () => {
    expect(typeOfFile("Orders.JSON")).toBe("application/json");
    expect(typeOfFile("a.b.csv")).toBe("text/csv");
    expect(typeOfFile("a.xlsx")).toBeNull();
    expect(typeOfText('  [{"a":1}]')).toBe("application/json");
    expect(typeOfText("a,b\n1,2")).toBe("text/csv");
  });

  it("builds a template with required columns first, and a command", () => {
    const table = { name: "plants", title: "Plants", required: ["plant", "plantName"], columns: ["language", "plant", "plantName"] };
    expect(csvTemplate(table)).toBe("plant,plantName,language\n");
    expect(curlExample("http://x", "plants", true)).toContain("X-Import-Key");
    expect(curlExample("http://x", "", false)).not.toContain("table=");
  });
});
