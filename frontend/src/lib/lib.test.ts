import { describe, expect, it } from "vitest";
import { appReducer, initialAppState } from "./app-state";
import { appendMessage, newSession, parseStoredSessions, titleFrom } from "./chat-sessions";
import { filterGraph, focusSubgraph, frameOf, isHighlightedLink, nodeColor, nodeSize, endpointId, TYPE_COLORS } from "./graph-utils";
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

  it("returns the same state when nothing changes", () => {
    expect(appReducer(initialAppState, { type: "clearHighlight" })).toBe(initialAppState);
    expect(appReducer(initialAppState, { type: "select", id: null })).toBe(initialAppState);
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
  const data: GraphData = {
    nodes: [node("1", "SalesOrder"), node("2", "Delivery"), node("3", "Product")],
    links: [
      { source: "1", target: "2", type: "FULFILLS" },
      { source: "2", target: "3", type: "X" },
    ],
  };

  it("colours highlighted nodes red and the selected node white", () => {
    expect(nodeColor(node("1", "SalesOrder"), new Set(["1"]), null)).toBe("#ef4444");
    expect(nodeColor(node("1", "SalesOrder"), new Set(), "1")).toBe("#ffffff");
    expect(nodeColor(node("2", "Delivery"), new Set(), null)).toBe(TYPE_COLORS.Delivery);
  });

  it("caps node size", () => {
    expect(nodeSize(node("1", "SalesOrder", 0))).toBe(1);
    expect(nodeSize(node("1", "SalesOrder", 999))).toBe(25);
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
