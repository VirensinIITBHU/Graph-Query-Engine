# Architecture

This document describes how the system is built and why. For setup and usage see the [README](README.md).

## 1. Data model

The SAP order-to-cash tables are loaded as a **property graph** in Neo4j, because the questions are about chains: order → delivery → billing → accounting. A chain is a walk along links, instead of a multi-way SQL join.

| Node | Key | Source table(s) |
|---|---|---|
| `Customer` | `id` (business partner) | business partners |
| `Product` | `id` (material) | products |
| `SalesOrder` | `id` (sales order) | sales order headers |
| `Delivery` | `id` (delivery document) | outbound delivery headers |
| `BillingDocument` | `id` (billing document) | billing document headers and items |
| `JournalEntry` | `id` (accounting document) | journal entry items |

| Relationship | Built from |
|---|---|
| `(Customer)-[:PLACED]->(SalesOrder)` | sold-to party on the order |
| `(SalesOrder)-[:CONTAINS]->(Product)` | order items |
| `(Delivery)-[:FULFILLS]->(SalesOrder)` | delivery items referencing the order |
| `(BillingDocument)-[:BILLED_FOR]->(Delivery)` | billing items referencing the delivery |
| `(BillingDocument)-[:BILLS_PRODUCT]->(Product)` | billing items (material) |
| `(BillingDocument)-[:POSTED_TO]->(JournalEntry)` | billing headers (accounting document) |

Billing documents reference deliveries in this data, not sales orders directly, so "billed" means "its delivery has a billing document". The agent's prompt states this explicitly; a model that assumed otherwise returned empty results.

**Trade-off.** Loading into a graph is slower than a bulk SQL load. The cost is paid once, at seeding; reads stay fast for multi-hop questions.

## 2. Graph analytics

The seed job ends with Neo4j Graph Data Science (GDS 2.6) over the projected graph:

| Property | Algorithm | Used for |
|---|---|---|
| `pagerank_score` | PageRank | influence; node size in the UI and the "influential" answers |
| `degree_centrality` | degree | bottlenecks (`ORDER BY degree_centrality DESC`) |
| `community_id` | Louvain | clusters shown in the node details |
| `wcc_component_id` | weakly connected components | disconnected islands (none in the sample) |

Analytics are precomputed so answers and the graph view never wait on algorithm runs. They are stored as node properties, which costs a little space.

## 3. Question answering (LangGraph)

```
question ─► guardrail ─► generate Cypher ─► execute (read-only) ─► summarise ─► answer
                 │ NO                          │ error, retries < 3
                 ▼                             └──────► back to generate
          refusal (no query)
```

| Step | What it does | Output |
|---|---|---|
| Guardrail | One YES/NO classification: is this about this dataset? Creative writing, chit-chat and attempts to change the rules are NO. Follow-ups that refer to an earlier in-domain turn are YES. | `is_in_domain` |
| Generate | Writes one read-only Cypher query from the schema, the rules and recent history. The prompt includes exact queries for the known question types. | `generated_cypher` |
| Execute | Checks the query (see §4), adds `LIMIT 50` when missing, runs it in a READ session, and collects the node IDs in the result. | `db_results`, `row_count`, `truncated`, `highlighted_nodes` |
| Summarise | Writes the answer from the returned rows only. It is told the row count and whether the list is partial. | `final_answer` |

Each question starts from a clean state (`initial_state`), so retry counts and errors cannot leak from one question to the next. Chat history is passed as context only; answers are not produced from it.

## 4. Safety layers

1. **Account.** The app and the agent connect as a read-only account (`llm_reader`). The seed job creates it, using the admin account.
2. **Session mode.** Every query runs in a Neo4j READ session, so the server refuses writes.
3. **Query check** (`app/agents/guards.py`). Write and procedure keywords (`CREATE`, `MERGE`, `DELETE`, `SET`, `REMOVE`, `CALL`, `LOAD`, …) are rejected as whole words, so identifiers like `OFFSET` pass. The query must start with a read clause.
4. **Row limit.** Every query gets a `LIMIT`; results that hit it are flagged as partial.

Layers 1 and 2 are the real guarantee. Layer 3 gives clearer errors and lets the model retry. Community Edition has no roles, so layer 1 cannot restrict what the account can read; it can only be restricted by the session mode.

## 5. Grounded answers

The highlights shown in the graph come from the query results, not from the answer text. Each returned value that matches a known node ID becomes a highlight; IDs that appear only in the prose are not highlighted. The response carries `nodes` (ID and label), so the UI can show each node's type.

**Why.** An earlier version found IDs by regular expression in the answer. A made-up or misquoted number could light up the wrong records. Taking highlights from the rows means the graph can only show what the query actually returned.

## 6. API

| Method and path | Purpose |
|---|---|
| `POST /api/chat` | Ask a question. Body: `query`, `session_id`, optional `context` (a selected node). Returns `text`, `cypher`, `nodes`, `row_count`, `truncated`, `latency`, `error_code`. |
| `GET /api/graph` | The whole graph: nodes with analytics fields and links. |
| `GET /api/node/{id}` | One node's properties, analytics and direct neighbours. `404` if unknown. |
| `GET /api/health` | `200` when the database answers, `503` otherwise. |

Errors: a rate limit from the model returns `429` with a readable message; other failures return `500` with a generic message (the detail is logged server-side, not returned).

## 7. Frontend

Next.js (App Router). The graph and chat are client components; the 2D/3D graph libraries load only in the browser (`next/dynamic` with `ssr: false`). Shared UI state is a small reducer (`src/lib/app-state.ts`) exposed through a context, which replaces the earlier window-event bus. Pure helpers (colouring, filtering, camera framing, chat sessions) live in `src/lib` and have unit tests.

## 8. Operations

- `docker compose` starts Neo4j, the backend, the frontend and a one-shot `seed` job.
- The backend has a Docker health check on `/api/health`; the frontend waits for it.
- Logs: one line per answered question (latency, row count, highlights, the query) and one per refused or failed question.
- Configuration is environment variables only (`.env`, from `.env.example`).

## 9. Testing

| Suite | Needs | Run with |
|---|---|---|
| Guards (unit) | nothing | `make test-backend` |
| Mocked API | nothing (LLM and database are fakes) | `make test-backend` |
| Data checks | the seeded database | `make test-data` |
| Live questions | the stack and an API key; skipped on rate limit | `make test-live` |
| Frontend | nothing | `make test-frontend` |

CI (`.github/workflows/ci.yml`) runs the backend unit and mocked suites and the frontend lint, types, tests and build on every push.

## 10. Known limits

- Single database, single process: no horizontal scaling.
- Chat history is in memory and per process.
- No authentication: the API is for local or trusted use.
- The model is a dependency for every question; the app reports its failures but does not work without one.
- LangChain and LangGraph are pinned to 2024-era versions. Upgrading them is a separate task.
