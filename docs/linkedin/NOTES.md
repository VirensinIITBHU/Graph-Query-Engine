# LinkedIn notes: facts and screenshots

Collected on 2026-12-24 from the local working copy (HEAD `9fb4706` plus the uncommitted changes that are committed alongside this file), with the stack started by `make up`. Every number below was read from the running app or database or measured on this machine. Anything that could not be checked is marked **not verified**.

## Read this before posting

- **The running database is not the plain sample.** It also holds rows imported through the app (12 files in `imported-data/`, written 2026-12-24 00:17), including the synthetic records from `docs/examples/synthetic-orders.json`. Their names start with "Synthetic" (3 customers, 1 plant). So the live numbers differ from the README:

  | | README (sample only) | Running database |
  |---|---|---|
  | Records (nodes) | 554 | 597 |
  | Links (relationships) | 1,050 | 1,122 |
  | Sales orders | 100 | 112 |
  | Orders with a valid invoice | 3 | 7 |
  | Orders whose invoice was cancelled | 80 | 82 |
  | Total order value | ₹70,878.31 | ₹1,29,757.81 |

  The screenshots show the running database, so synthetic names appear in 05 (plant SY01), 07 (order list) and the network views. Quote the sample numbers only with the words "in the sample data".
- One synthetic delivery ships for an order of a real sample customer (320000083 → plant SY01). That comes from the synthetic file, not from a bug.

## Screenshots (`docs/linkedin/`)

All are 3200×2000 PNGs (1600×1000 viewport, device scale factor 2), taken with Playwright and headless Chromium, with the cursor and caret hidden. The 3D view was drawn with software WebGL (SwiftShader). Answers are real model output; nothing was edited.

| File | What it shows |
|---|---|
| `01-network-3d.png` | All 597 records in 3D, rotated and zoomed to fill the panel |
| `02-network-2d.png` | All 597 records in 2D |
| `03-answer-in-graph.png` | "Trace order 740543 from start to finish." The network is focused on the answer's records (15 of 597), with the chat beside it |
| `04-cypher.png` | The same answer with "How I got this" open (verified query) |
| `05-ai-written-cypher.png` | A 3-relationship question that no verified query covers: the model wrote the Cypher (badge "AI-written query") |
| `06-hindi.png` | "कितने ऑर्डर के इनवॉइस रद्द हुए?", answered in Hindi from a verified query |
| `07-overview.png` | The overview funnel, with order 740543's dated replay played to the end |
| `08-add-data-preview.png` | New feature: Add data, check and preview of `docs/examples/new-order.json` (a dry run, nothing saved) |
| `09-add-data-error.png` | New feature: a pasted CSV with one bad row; nothing is imported and the problems are named by row |
| `10-add-data-api.png` | New feature: the same import for other systems, the `curl` call shown in the app |
| `demo.mp4` | 14.5 s, 1600×1000, H.264, 1.7 MB: the 3D graph rotating, then "Trace order 740543…" and the network focusing on its records |

Not captured: the live refresh of open pages after a real import (feature 6 below). Showing it would mean writing to the database, and this run only did dry runs.

## Features added or changed since commit 9fb4706

All of these are in the uncommitted changes that this commit adds. The "why" comes from the README, ARCHITECTURE.md, the guide and code comments. Any motivation beyond those is **not verified**.

| # | Feature | What it does | Why (as the docs state it) | Main file |
|---|---|---|---|---|
| 1 | Import API | `POST /api/import` accepts JSON, JSON Lines, CSV or TSV. `dry_run=true` checks without saving, and `table=` names the record type. `GET /api/import/tables` lists types and columns. `GET /api/revision` reports a value that changes with the data | "Takes new data … in the app or through the API"; "Another system can send the same files" | `backend/app/api/imports.py` |
| 2 | Checked, all-or-nothing imports | Every row is validated (dates, plain numbers, INR only, required fields, keys). One bad row rejects the whole file with up to 20 problems named by row. A row with an existing key updates that record, and an empty cell never erases a value | "One bad row stops the whole file, and the answer says which row to fix" | `backend/app/services/importing.py` |
| 3 | Order-independent relinking in one transaction | Imported rows are merged with all rows so far, and the same loader as the seed job rebuilds every link in one transaction. Analytics run again afterwards | "Files can arrive in any order, corrections leave no old links, and the result equals a fresh seed"; "readers never see a half-loaded graph" | `backend/app/services/graph_builder.py` (`load`) |
| 4 | One table definition for seed and imports | Table keys, required columns and references live in one place. The seed job loads the sample plus `imported-data/`, so imported rows survive `make seed FORCE_SEED=1` and `make reset` | Imported rows "survive a rebuild of the graph" | `backend/app/services/dataset.py`, `backend/cli/seed_db.py` |
| 5 | Add data window | File picker or drag and drop, or pasted text, plus record type detection, a CSV template download, an import key field when one is required, the check and preview, then "Add to the graph" and "See order N" | Same as 1 | `frontend/src/components/import/ImportModal.tsx`, `frontend/src/lib/imports.ts` |
| 6 | Live refresh | Open pages poll `/api/revision` every 10 s (not while the tab is hidden). When it changes, the overview, network, order replay and node details load again | "Open pages update by themselves" | `frontend/src/lib/app-context.tsx`, `frontend/src/lib/app-state.ts` |
| 7 | Agent learns new IDs | The cache of known IDs and names is cleared after an import, so the chat recognises new records. It reads a local copy, because "an import may reset the cache at any moment" | Code comment | `backend/app/agents/workflow.py` |
| 8 | Orders without a known customer | Order lists and the journey fall back to `soldToParty` when the customer record is missing, so an imported order is never hidden | **Not verified** (no stated reason; inferred from the code) | `backend/app/api/graph.py` |
| 9 | Optional import key | With `IMPORT_API_KEY` set, imports need the `X-Import-Key` header. CORS allows that header | "Set it if anyone other than you can reach the backend" | `backend/app/api/imports.py`, `.env.example` |
| 10 | Examples, tests, docs | `docs/examples/` (one order, a CSV, a synthetic set). `tests/test_importing.py` (17 tests), now in CI and `make test-backend`. README, ARCHITECTURE and the in-app guide describe imports | | `backend/tests/test_importing.py` |

## Counts from the running database

Queried through the app's read-only account at the time of the screenshots.

- **Nodes:** 597
- **Relationships:** 1,122
- **Node types:** 7. BillingDocument 171, JournalEntry 131, SalesOrder 112, Delivery 94, Product 72, Customer 11, Plant 6
- **Relationship types:** 8. BILLS_PRODUCT 256, CONTAINS 182, BILLED_FOR 171, POSTED_TO 131, PLACED 112, FULFILLS 94, SHIPS_FROM 94, CANCELS 82
- **Orders by status:** invoice_cancelled 82, no_delivery 18, invoiced 7, not_invoiced 5

## Cypher from screenshot 04 (verified query `order_flow`)

```cypher
MATCH (so:SalesOrder {id: '740543'})
OPTIONAL MATCH (c:Customer)-[:PLACED]->(so)
OPTIONAL MATCH (d:Delivery)-[:FULFILLS]->(so)
OPTIONAL MATCH (i:BillingDocument {kind: 'invoice'})-[:BILLED_FOR]->(d)
OPTIONAL MATCH (x:BillingDocument)-[:CANCELS]->(i)
OPTIONAL MATCH (i)-[:POSTED_TO]->(j:JournalEntry)
RETURN so.id AS salesOrder, so.flowStatus AS status, so.totalNetAmount AS orderAmount,
       c.id AS customer, c.name AS customerName, d.id AS delivery,
       left(d.actualGoodsMovementDate, 10) AS goodsIssuedOn, i.id AS invoice,
       i.totalNetAmount AS invoiceAmount, i.status AS invoiceStatus, x.id AS cancellationDocument,
       left(x.creationDate, 10) AS cancelledOn, j.id AS journalEntry
LIMIT 200
```

Rows (1):

| salesOrder | status | orderAmount | customer | customerName | delivery | goodsIssuedOn | invoice | invoiceAmount | invoiceStatus | cancellationDocument | cancelledOn | journalEntry |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 740543 | invoiced | 245.9 | 320000082 | Nguyen-Davis | 80754575 | 2025-04-29 | 90628265 | 245.9 | valid | null | null | 9400123662 |

Answer shown: "Order 740543 was placed by customer Nguyen-Davis (320000082), goods were issued on 2025-04-29, invoice 90628265 was issued for 245.9 INR, and journal entry 9400123662 recorded the transaction."

## Cypher from screenshot 05 (written by the model)

Question: "For customer 320000083, which plants shipped the deliveries for their orders, and how many deliveries came from each plant?" No verified query covers deliveries per plant for one customer. The app labelled it "AI-written query".

```cypher
MATCH (c:Customer {id: '320000083'})
MATCH (c)-[:PLACED]->(so:SalesOrder)
MATCH (d:Delivery)-[:FULFILLS]->(so)
MATCH (d)-[:SHIPS_FROM]->(p:Plant)
WITH p.id AS plantId, p.name AS plantName,
count(DISTINCT d.id) AS deliveryCount
RETURN plantId, plantName, deliveryCount
ORDER BY deliveryCount DESC
LIMIT 50
```

Rows (2):

| plantId | plantName | deliveryCount |
|---|---|---|
| WB05 | Cookmouth Plant | 72 |
| SY01 | Synthetic Jaipur Plant | 1 |

Checked before the screenshot. My own query `(:Customer {id:'320000083'})-[:PLACED]->(:SalesOrder)<-[:FULFILLS]-(d:Delivery)-[:SHIPS_FROM]->(pl:Plant)` with `count(DISTINCT d)` returns the same two rows, and so does the SQL below. Note: the same question asked once earlier through the API produced a different query, with an extra `(so)-[:CONTAINS]->(p:Product)` match. It returned the same rows. AI-written queries are not deterministic between runs.

## Graph vs SQL: one 3-relationship question

Question: for customer 320000083, how many deliveries shipped from each plant?

Path: Customer -[PLACED]-> SalesOrder <-[FULFILLS]- Delivery -[SHIPS_FROM]-> Plant (3 relationships).

```cypher
MATCH (:Customer {id:'320000083'})-[:PLACED]->(so:SalesOrder)<-[:FULFILLS]-(d:Delivery)-[:SHIPS_FROM]->(pl:Plant)
RETURN pl.id AS plant, pl.name AS name, count(DISTINCT d) AS deliveries ORDER BY deliveries DESC
```

The equivalent SQL on the source tables uses **4 JOINs** (5 tables). The plant and the order reference sit on the delivery *items*, and the delivery header is joined because the graph only has a Delivery for an existing header:

```sql
SELECT p.plant, p.plantName, COUNT(DISTINCT di.deliveryDocument) AS deliveries
FROM business_partners bp
JOIN sales_order_headers so       ON so.soldToParty = bp.businessPartner
JOIN outbound_delivery_items di   ON di.referenceSdDocument = so.salesOrder
JOIN outbound_delivery_headers dh ON dh.deliveryDocument = di.deliveryDocument
JOIN plants p                     ON p.plant = di.plant
WHERE bp.businessPartner = '320000083'
GROUP BY p.plant, p.plantName
ORDER BY deliveries DESC;
```

For the SQL, the JSONL was loaded into an in-memory SQLite database with the same merge the seed job uses (sample rows, then `imported-data/` rows by key, via `app.services.dataset.load_all`). Rows loaded: business_partners 11, sales_order_headers 112, outbound_delivery_headers 94, outbound_delivery_items 149, plants 45.

**Both return the same result:** WB05 Cookmouth Plant 72, SY01 Synthetic Jaipur Plant 1.

Speed, measured on this machine (200 runs each):

| Engine | Median | p95 | What is measured |
|---|---|---|---|
| SQLite 3, in memory, no indexes, in-process | **0.103 ms** | 0.107 ms | query execution in the same Python process |
| Neo4j 5.17 (Docker), server time | 1.0 ms | 2 ms | `result_available_after + result_consumed_after`, after 20 warm-up runs |
| Neo4j, client round trip | 1.53 ms | 4.31 ms | Python driver over Bolt to the container |

**SQL was faster here, about 10×.** At this size (hundreds of rows) the graph has no speed advantage, and the comparison is not like for like (in-process SQLite vs a database server over the network). The fair claim is about the query's shape, not speed: 1 pattern line in Cypher vs 4 JOINs over item-level tables in SQL.

## Test results (run 2026-12-24 against the running stack)

| Suite | Command | Ran | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| Backend unit + mocked API (guards, answers, mocked API, imports) | `make test-backend` | 72 | 72 | 0 | 0 |
| Data checks against the database | `make test-data` | 11 tests (17 checks with subtests) | 5 tests | 6 tests (12 checks) | 0 |
| Live questions through the real model | `python3 -m unittest tests.test_chat_queries` | 14 | 3 | 4 | 7 |
| Frontend unit tests (Vitest) | `make test-frontend` | 27 | 27 | 0 | 0 |
| Frontend lint, type check, production build | `make test-frontend` | | all passed | | |

- **Every data-check and live failure compares against sample-only numbers** and gets the imported data's numbers. For example: 112 orders vs 100 expected, total ₹1,29,757.81 vs ₹70,878.31, 82 cancelled vs 80. The README warns about this: "adding data changes some results, and then `make test-data` and `make test-live` fail too." The safety checks passed (read-only account cannot write, flow status matches the links, every verified query runs).
- The 7 live tests were skipped because the model's rate limit was reached ("model rate limit reached; re-run later").
- To get an all-green run, test against the sample only: move `imported-data/` aside and run `make seed FORCE_SEED=1`. **Not done**, because it would change your database.

## Bugs and surprises (from commit messages and code comments only)

- **Invoices and cancellations in one table** doubled every count and hid that only 3 invoices are still valid (commit `3dde69d`; ARCHITECTURE.md).
- **Numbers arrive as text** in the source: "Left that way, sorting is alphabetical and sums fail" (`dataset.py`; commit `3dde69d` "Store amounts as numbers").
- **`sum(DISTINCT x)` silently drops records that share an amount**, so the guard rejects it and tells the model to use `WITH DISTINCT node` first (`guards.py`).
- **Neo4j runs a query with an unknown label or property and quietly returns nothing.** The warning is turned into an error the model can fix (`guards.py`, `unknown_names`).
- **Directed analytics gave products zero connections**, because products only have incoming links. The analytics now use an undirected projection (`gds_analytics.py`; commit `3dde69d`).
- **The same question produced different queries and sometimes different answers**, which led to the verified queries (ARCHITECTURE.md §3).
- **Highlights were found by a regex over the answer text.** Now only IDs returned by the query are highlighted (commit `6904222`).
- **Per-question state carried over into retries**; prompts built with f-strings had brace-escaping bugs (commit `6904222`).
- **2D clicks were unreliable.** Clicks are now worked out from node positions with a margin, and tiny mouse movements are ignored (commit `9fb4706`).
- **An import can clear the ID cache while a question is being answered**, so the agent reads a local copy (`workflow.py`, uncommitted change).
- **An empty CSV cell must not erase an existing value** on update (`importing.py`).

## Where the sales dataset came from

**Unknown.** No file in the repository names a source or license. README.md says: "Its original source is not documented in this repository, so check the origin and license before reusing it."

## How this was produced

- Stack: `make up` with the existing `.env`. No key was printed, screenshotted or committed.
- Screenshots and video: Playwright (Python) driving headless Chromium; video cut and encoded with ffmpeg. The capture scripts are not part of the repository.
- The SQLite comparison and timings used throwaway scripts outside the repository.
