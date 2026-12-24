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
| `Plant` | `id` (plant) | plants, only the 5 that deliveries ship from |

| Relationship | Built from |
|---|---|
| `(Customer)-[:PLACED]->(SalesOrder)` | sold-to party on the order |
| `(SalesOrder)-[:CONTAINS]->(Product)` | order items |
| `(Delivery)-[:FULFILLS]->(SalesOrder)` | delivery items referencing the order |
| `(BillingDocument)-[:BILLED_FOR]->(Delivery)` | billing items referencing the delivery |
| `(BillingDocument)-[:BILLS_PRODUCT]->(Product)` | billing items (material) |
| `(BillingDocument)-[:POSTED_TO]->(JournalEntry)` | billing headers (accounting document) |
| `(BillingDocument)-[:CANCELS]->(BillingDocument)` | billing headers (cancelled billing document) |
| `(Delivery)-[:SHIPS_FROM]->(Plant)` | delivery items (plant) |

**Invoices and cancellations.** The source keeps both in one table: 83 invoices (type F2) and 80 documents that cancel one (type S1). Treating them alike doubles every count and hides that only 3 invoices are still valid. The loader sets `kind` (`invoice` / `cancellation`) and, on invoices, `status` (`valid` / `cancelled`).

**Order status.** Every `SalesOrder` gets one `flowStatus`, computed once in `graph_builder.py` and used everywhere:

| Status | Meaning | Orders |
|---|---|---|
| `no_delivery` | no delivery exists | 14 |
| `not_invoiced` | delivery, never an invoice | 3 |
| `invoice_cancelled` | invoiced, but no invoice is valid any more | 80 |
| `invoiced` | has a valid invoice | 3 |

**Left out on purpose.** `payments_accounts_receivable` repeats the journal entries and contains no customer payments. `product_plants` and `product_storage_locations` have no quantities.

**Versioning.** `DATA_VERSION` is stored on the orders as the last step of a load. When it differs from the code, the `seed` job clears and rebuilds the graph, so an interrupted or outdated load repairs itself.

**Trade-off.** Loading into a graph is slower than a bulk SQL load. The cost is paid once, at seeding; reads stay fast for multi-hop questions.

**Imports.** `POST /api/import` checks a file (`importing.py`), merges its rows with everything loaded so far, and runs the same loader as the seed job in one transaction, so readers never see a half-loaded graph. Links are rebuilt from the full set each time. This costs more than touching only the new rows, but files can arrive in any order, corrections leave no old links, and the result equals a fresh seed. Imported rows are stored in `imported-data/`, written only after the database commit. Analytics then run again; the API reports a new `revision`, which open pages poll every 10 seconds.

## 2. Graph analytics

The seed job ends with Neo4j Graph Data Science (GDS 2.6) over the graph, treating links as undirected so that every link counts for both ends:

| Property | Algorithm | Used for |
|---|---|---|
| `pagerank_score` | PageRank | influence; node size in the UI and the "influential" answers |
| `degree_centrality` | degree | bottlenecks (`ORDER BY degree_centrality DESC`) |
| `community_id` | Louvain | clusters shown in the node details |
| `wcc_component_id` | weakly connected components | disconnected islands (none in the sample) |

Analytics are precomputed so answers and the graph view never wait on algorithm runs. They are stored as node properties, which costs a little space.

## 3. Question answering (LangGraph)

```
question ─► route ─┬─ off-topic or unknown ID ─► fixed reply, no query
                   ├─ verified query ──────────┐
                   └─ write Cypher ─► guards ──┴─► run (read-only) ─► answer ─► check
                          ▲                              │ error, up to 3 attempts
                          └──────────────────────────────┘
```

| Step | What it does |
|---|---|
| Route | One model call returns JSON: on topic or not, the language, and either a verified query with parameters or none. IDs and names are resolved against real records. |
| Verified query | One of the hand-written queries in `verified_queries.py`. Parameters are passed separately, never pasted into the query. |
| Write Cypher | Only when no verified query fits. The error of a failed attempt is fed back. |
| Answer | The model reads at most 15 rows, the true row count, exact totals, and one plain sentence saying what the rows are. |
| Check | See §5. |

**Why verified queries.** The same question used to produce different queries, and sometimes different answers. Picking from a tested list removes that for the common questions. The UI labels which kind was used.

## 4. Safety layers

1. **Session mode.** Every query runs in a Neo4j READ session, so the server refuses writes. This is the real guarantee.
2. **Account.** The chat and the views connect as `llm_reader`, not as admin; only imports use the admin account. Community Edition has no roles, so this account alone does not restrict anything.
3. **Query check** (`guards.py`). Write and procedure keywords are rejected as whole words, and the query must start with a read clause.
4. **Limits.** Results are capped at 200 rows and queries at 15 seconds.

Two checks catch queries that run but mislead: a label, link or property that does not exist (Neo4j only warns and returns nothing), and `sum(DISTINCT amount)`, which drops records that share a price.

## 5. Grounded answers

- **Numbers and IDs.** Each one in the answer must appear in the rows, row count, totals or question (`presentation.py`). If not, the model gets one rewrite; after that the user sees the rows instead.
- **Key figures.** When a long list is quoted in part, the answer must state its full length; a ranking must state the winning figure. Larger numbers written as words are turned into digits so they are checked too.
- **What it cannot do.** It does not understand sentences. A wrong claim without a wrong number can pass, which is why the model is told what the rows mean, and why the live tests check wording too.
- **Charts, tables and highlights** are built from the rows, never from the model's text.
- **Fixed replies** for refusals, unknown IDs and empty results are written by hand in all three languages.

## 6. API

| Method and path | Purpose |
|---|---|
| `POST /api/chat/stream` | Ask a question. Server-sent events: `step` (understanding, writing, reading, answering), then `answer` or `error`. |
| `POST /api/chat` | The same answer in one response: `text`, `cypher`, `source`, `checked`, `nodes`, `table`, `chart`, `row_count`, `truncated`, `latency`, `error_code`. |
| `GET /api/overview` | Orders and value per stage and per status. |
| `GET /api/orders?status=` | Orders, largest first, optionally in one status. |
| `GET /api/order/{id}/journey` | One order's status and dated events. |
| `GET /api/graph` | The whole graph: nodes with analytics fields and links. |
| `GET /api/node/{id}` | One node's properties, analytics and direct neighbours. `404` if unknown. |
| `POST /api/import?table=&dry_run=` | Add or update records. The body is the file (JSON, JSON Lines, CSV or TSV). `422` lists the rows to fix. |
| `GET /api/import/tables` | Record types with their columns, and whether a key is needed. |
| `GET /api/revision` | A value that changes when the data does. |
| `GET /api/health` | `200` when the database answers, `503` otherwise. |

Errors: a rate limit from the model returns `429` with a readable message; other failures return `500` with a generic message (the detail is logged server-side, not returned).

## 7. Frontend

Next.js (App Router). The graph and chat are client components; the 2D/3D graph libraries load only in the browser (`next/dynamic` with `ssr: false`). The Overview tab is the default; the Network tab loads when opened. Shared UI state is a small reducer (`src/lib/app-state.ts`) exposed through a context, which replaces the earlier window-event bus. Pure helpers (colouring, filtering, camera framing, chat sessions) live in `src/lib` and have unit tests.

## 8. Operations

- `docker compose` starts Neo4j, the backend, the frontend and a one-shot `seed` job.
- The backend has a Docker health check on `/api/health`; the frontend waits for it.
- The backend starts only after the `seed` job has finished.
- Logs: one line per answered question (latency, which verified query or `ai_written`, row count, the query), and a warning when an answer fails the check.
- Configuration is environment variables only (`.env`, from `.env.example`).

## 9. Testing

| Suite | Needs | Run with |
|---|---|---|
| Guards, routing, answer check, charts, imports | nothing | `make test-backend` |
| Mocked API | nothing (LLM and database are fakes) | `make test-backend` |
| Data checks | the seeded database | `make test-data` |
| Live questions | the stack and an API key; skipped on rate limit | `make test-live` |
| Frontend | nothing | `make test-frontend` |

CI (`.github/workflows/ci.yml`) runs the backend unit and mocked suites and the frontend lint, types, tests and build on every push.

## 10. Known limits

- Single database, single process: no horizontal scaling.
- Chat history is in memory and per process.
- No authentication, apart from an optional key for imports: the API is for local or trusted use.
- Imports assume one backend process; the lock that keeps them in order is in memory.
- The model is a dependency for every question; the app reports its failures but does not work without one.
- LangChain and LangGraph are pinned to 2024-era versions. Upgrading them is a separate task.
