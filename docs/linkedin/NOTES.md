# LinkedIn notes: facts and screenshots

Collected on 2026-12-24/25 from the local working copy, with the stack started by `make up`. The database held **the sample data only**: rows imported earlier were moved out of the project and the graph was rebuilt with `make seed FORCE_SEED=1`. Every number below was read from the running app or database, or measured on this machine. Anything that could not be checked is marked **not verified**.

## Screenshots (`docs/linkedin/`)

All are 3200×2000 PNGs (1600×1000 viewport, device scale factor 2), taken with Playwright and headless Chromium, with the cursor and caret hidden. The 3D view was drawn with software WebGL (SwiftShader). Answers are real model output; nothing was edited.

| File | What it shows |
|---|---|
| `01-network-3d.png` | All 554 records in 3D, rotated and zoomed to fill the panel |
| `02-network-2d.png` | All 554 records in 2D |
| `03-answer-in-graph.png` | "Trace order 740543 from start to finish." The network is focused on the answer's records (15 of 554), with the chat beside it. The view was panned by dragging so the legend does not cover the chain |
| `04-cypher.png` | The same answer with "How I got this" open (verified query) |
| `05-ai-written-cypher.png` | A 3-relationship question that no verified query covers: the model wrote the Cypher (badge "AI-written query") |
| `06-hindi.png` | "कितने ऑर्डर के इनवॉइस रद्द हुए?", answered in Hindi (80) from a verified query |
| `07-overview.png` | The overview funnel, with order 740543's dated replay played to the end |
| `08-add-data-preview.png` | New feature: Add data, check and preview of `docs/examples/new-order.json` (a dry run, nothing saved) |
| `09-add-data-error.png` | New feature: a pasted CSV with one bad row; nothing is imported and the problems are named by row |
| `10-add-data-api.png` | New feature: the same import for other systems, the `curl` call shown in the app |
| `demo.mp4` | 13.5 s, 1600×1000, H.264, 1.4 MB. Two clips joined: 6 s of the 3D graph rotating, then 7.5 s of the answer to "Trace order 740543…" with the network focusing on its records. The 5 s wait for the answer in between was cut |

Not captured: the live refresh of open pages after a real import (feature 6 below). Showing it would mean writing to the database, and this run only did dry runs.

Model used: `openai/gpt-oss-20b` throughout. Screenshots 01–02 and 07–10 need no model. 03–06 and the video were answered through OpenRouter, because the Groq free tier's limit of 100 requests a day had been reached. It is the same model name on both providers.

## Features added or changed since commit b15eb2c

The "why" comes from the README, ARCHITECTURE.md, the guide and code comments. Any motivation beyond those is **not verified**.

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

## Counts from the running database (sample data)

Queried through the app's read-only account.

- **Nodes:** 554
- **Relationships:** 1,050
- **Node types:** 7. BillingDocument 163 (83 invoices + 80 cancellations), JournalEntry 123, SalesOrder 100, Delivery 86, Product 69, Customer 8, Plant 5
- **Relationship types:** 8. BILLS_PRODUCT 245, CONTAINS 167, BILLED_FOR 163, POSTED_TO 123, PLACED 100, FULFILLS 86, SHIPS_FROM 86, CANCELS 80
- **Orders by status:** invoice_cancelled 80, no_delivery 14, not_invoiced 3, invoiced 3
- **Total order value:** ₹70,878.31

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

Answer in the screenshot: "The order 740543 was created for customer 320000082 Nguyen-Davis, amount 245.9 INR, goods were issued on 2025-04-29, invoiced as 90628265 with a valid invoice status, and a journal entry 9400123662 was recorded. No cancellation occurred."

## Cypher from screenshot 05 (written by the model)

Question: "Count the cancelled invoices per plant: follow each cancelled invoice to the delivery it billed and the plant that delivery shipped from." No verified query covers this (the closest, `deliveries_by_plant`, counts all deliveries). The app labelled it "AI-written query".

```cypher
MATCH (c:BillingDocument {kind:'cancellation'})
MATCH (c)-[:CANCELS]->(inv:BillingDocument {kind:'invoice'})
MATCH (inv)-[:BILLED_FOR]->(del:Delivery)
MATCH (del)-[:SHIPS_FROM]->(pl:Plant)
WITH pl, count(DISTINCT c) AS cancelledCount
RETURN pl.id AS plantId, pl.name AS plantName, cancelledCount
ORDER BY cancelledCount DESC
LIMIT 50
```

Rows (4):

| plantId | plantName | cancelledCount |
|---|---|---|
| WB05 | Cookmouth Plant | 71 |
| 1301 | North Matthewview Plant | 7 |
| KA05 | Jessicaside Plant | 1 |
| MH05 | East Adrianamouth Plant | 1 |

Answer in the screenshot: "There are 71 cancelled invoices from Cookmouth Plant, 7 from North Matthewview Plant, 1 from Jessicaside Plant, and 1 from East Adrianamouth Plant."

Checked before the screenshot, by two independent routes that both return exactly these 4 rows (71 + 7 + 1 + 1 = 80, all cancelled invoices):
- my own Cypher: `MATCH (pl:Plant)<-[:SHIPS_FROM]-(d:Delivery)<-[:BILLED_FOR]-(i:BillingDocument {kind:'invoice'})<-[:CANCELS]-(:BillingDocument) RETURN pl.id, pl.name, count(DISTINCT i)`
- the SQL below, on the source JSONL.

The model counts cancellation documents (`count(DISTINCT c)`), not invoices. That gives the same numbers here because each cancelled invoice has exactly one cancellation.

### The same question worded differently failed, and the fix

First wording: "For each plant, how many invoices for deliveries shipped from it were later cancelled?" Asked twice (once on Groq, once on OpenRouter), the model wrote a query that returned 0 rows both times, and the app answered "No matching records were found in the data." The query from the first attempt:

```cypher
MATCH (p:Plant)-[:SHIPS_FROM]->(d:Delivery)
MATCH (d)-[:BILLED_FOR]->(inv:BillingDocument)
WHERE inv.kind = 'invoice' AND inv.status = 'valid'
MATCH (canc:BillingDocument)-[:CANCELS]->(inv)
WHERE canc.kind = 'cancellation'
WITH p, count(DISTINCT inv.id) AS cancelledInvoices
RETURN p.id AS plantId, cancelledInvoices
ORDER BY cancelledInvoices DESC
LIMIT 50
```

It reverses two relationships (`SHIPS_FROM` and `BILLED_FOR`) and asks for *valid* invoices that were cancelled. At the time the safety checks passed it, because every label, relationship and property exists. Neo4j ran it without a warning and found nothing, so the agent had no error to retry on. The answer was not wrong in a misleading way: it said nothing was found and showed the query.

**Fixed afterwards** (this branch, `backend/app/agents/guards.py` and `workflow.py`):
- **Backwards arrows are turned round before the query runs** (`fix_directions`). Each relationship type goes one way only, so a reversed arrow between two known labels has exactly one correct reading. The corrected query is what "How I got this" shows. An arrow between the wrong labels is sent back to the model with the reason (`wrong_directions`).
- **Filters the data can never meet are sent back** (`impossible_filters`): an invoice that a cancellation CANCELS filtered on `status = 'valid'`, and any status filter on a cancellation document, which has no status. The model wrote both kinds during testing. Only required `MATCH` patterns count, so `OPTIONAL MATCH` and `WHERE NOT (...)` are left alone.
- **An AI-written query that runs but finds nothing is sent back once** with a hint to check directions and filters. If the next one also finds nothing, the reply is still "No matching records were found".
- On a retry the model sees every problem found so far, a lead-in line before the query is dropped, and every sent-back query is logged with its reason.

Measured on OpenRouter (`openai/gpt-oss-20b`, sample data):

| Version | First wording, correct answers | Notes |
|---|---|---|
| Before the fix | 0 of 2 | 0 rows, "No matching records were found" |
| With the checks, sending every problem back to the model | 1 of 5 | the model fixed one problem and brought back another until the 3 attempts ran out; the reply was "I couldn't turn that into a working query" |
| With backwards arrows turned round automatically | 5 of 5 | plus 2 of 2 for the second wording |

Of the 7 final answers, 6 returned the 4 rows above (71, 7, 1, 1). One also listed the fifth plant, 1920, with 0, which is also correct (checked by running its query). One run in five still needed one retry for the 'valid' filter. These are 7 runs, not a benchmark: an AI-written query can still be wrong in ways no check catches, which is why the common questions use verified queries.

## Graph vs SQL: one 3-relationship question

Question: how many cancelled invoices per plant?

Path: Plant <-[SHIPS_FROM]- Delivery <-[BILLED_FOR]- Invoice <-[CANCELS]- Cancellation (3 relationships).

```cypher
MATCH (pl:Plant)<-[:SHIPS_FROM]-(d:Delivery)<-[:BILLED_FOR]-(i:BillingDocument {kind:'invoice'})<-[:CANCELS]-(:BillingDocument)
RETURN pl.id AS plant, pl.name AS name, count(DISTINCT i) AS cancelledInvoices
ORDER BY cancelledInvoices DESC, plant
```

The equivalent SQL on the source tables uses **5 JOINs** (6 table references). The plant sits on the delivery items, and the delivery reference on the billing items. The billing header table is joined twice: once as the invoice, once as its cancellation (type S1). The loader uses the same rule (`billingDocumentType = 'S1'` means cancellation).

```sql
SELECT p.plant, p.plantName, COUNT(DISTINCT inv.billingDocument) AS cancelledInvoices
FROM plants p
JOIN outbound_delivery_items di    ON di.plant = p.plant
JOIN outbound_delivery_headers dh  ON dh.deliveryDocument = di.deliveryDocument
JOIN billing_document_items bi     ON bi.referenceSdDocument = dh.deliveryDocument
JOIN billing_document_headers inv  ON inv.billingDocument = bi.billingDocument AND inv.billingDocumentType <> 'S1'
JOIN billing_document_headers can  ON can.cancelledBillingDocument = inv.billingDocument AND can.billingDocumentType = 'S1'
GROUP BY p.plant, p.plantName
ORDER BY cancelledInvoices DESC, p.plant;
```

For the SQL, the sample JSONL was loaded into an in-memory SQLite database with the seed job's own reader (`app.services.dataset.load_all`). Rows loaded: plants 44, outbound_delivery_items 137, outbound_delivery_headers 86, billing_document_items 245, billing_document_headers 163 (no missing document types).

**Both return the same result:** WB05 Cookmouth Plant 71, 1301 North Matthewview Plant 7, KA05 Jessicaside Plant 1, MH05 East Adrianamouth Plant 1.

Speed, measured on this machine (200 runs each):

| Engine | Median | p95 | What is measured |
|---|---|---|---|
| SQLite 3, in memory, no indexes, in-process | **0.271 ms** | 0.278 ms | query execution in the same Python process |
| Neo4j 5.17 (Docker), server time | 1.0 ms | 1 ms | `result_available_after + result_consumed_after`, after 20 warm-up runs; Neo4j reports whole milliseconds |
| Neo4j, client round trip | 0.811 ms | 1.471 ms | Python driver over Bolt to the container |

**SQL was faster here, about 3–4×.** At this size (a few hundred rows) the graph has no speed advantage, and the comparison is not like for like (in-process SQLite vs a database server over the network). The fair claim is about the query's shape, not speed: 1 pattern line in Cypher vs 5 JOINs, including a self-join, over item-level tables in SQL.

## Test results (sample data, same code as this commit)

| Suite | Command | Ran | Passed | Failed | Skipped |
|---|---|---|---|---|---|
| Backend unit + mocked API (guards, answers, mocked API, imports) | `make test-backend` | 88 | 88 | 0 | 0 |
| Data checks against the database | `make test-data` | 11 | 11 | 0 | 0 |
| Live questions through the real model (OpenRouter, `openai/gpt-oss-20b`) | `python3 -m unittest tests.test_chat_queries` | 14 | 14 | 0 | 0 |
| Frontend unit tests (Vitest) | `make test-frontend` | 27 | 27 | 0 | 0 |
| Frontend lint, type check, production build | `make test-frontend` | | all passed | | |

- Backend unit tests: 88 after the query-check fix above (72 before it, 16 new). Frontend results are from 2026-12-24; the frontend has not changed since.
- The live suite was run again after the fix, on OpenRouter: 14 ran, 14 passed.
- The data checks and live questions were run on 2026-12-24/25 after the sample-only reseed. The same live suite on Groq ran 6 questions, all passing, and skipped 8 because Groq's free tier allows 100 requests a day.
- With the extra imported rows still loaded, the data checks and 3–4 live questions failed. All of those failures compared against sample-only numbers (e.g. 112 orders vs 100 expected, 82 cancelled vs 80). The README warns that adding data makes these suites fail.

## Bugs and surprises (from commit messages and code comments only)

- **Invoices and cancellations in one table** doubled every count and hid that only 3 invoices are still valid (commit `6d230f4`; ARCHITECTURE.md).
- **Numbers arrive as text** in the source: "Left that way, sorting is alphabetical and sums fail" (`dataset.py`; commit `6d230f4` "Store amounts as numbers").
- **`sum(DISTINCT x)` silently drops records that share an amount**, so the guard rejects it and tells the model to use `WITH DISTINCT node` first (`guards.py`).
- **Neo4j runs a query with an unknown label or property and quietly returns nothing.** The warning is turned into an error the model can fix (`guards.py`, `unknown_names`).
- **Directed analytics gave products zero connections**, because products only have incoming links. The analytics now use an undirected projection (`gds_analytics.py`; commit `6d230f4`).
- **The same question produced different queries and sometimes different answers**, which led to the verified queries (ARCHITECTURE.md §3).
- **Highlights were found by a regex over the answer text.** Now only IDs returned by the query are highlighted (commit `21ba219`).
- **Per-question state carried over into retries**; prompts built with f-strings had brace-escaping bugs (commit `21ba219`).
- **2D clicks were unreliable.** Clicks are now worked out from node positions with a margin, and tiny mouse movements are ignored (commit `b15eb2c`).
- **An import can clear the ID cache while a question is being answered**, so the agent reads a local copy (`workflow.py`).
- **An empty CSV cell must not erase an existing value** on update (`importing.py`).

## Where the sales dataset came from

**Unknown.** No file in the repository names a source or license. README.md says: "Its original source is not documented in this repository, so check the origin and license before reusing it."

## How this was produced

- Stack: `make up` with the existing `.env`. No key was printed, screenshotted or committed. For the model calls, only the backend was pointed at OpenRouter, through a temporary Compose override outside the repository. It was switched back to the `.env` settings (Groq) afterwards.
- Screenshots and video: Playwright (Python) driving headless Chromium; video cut and encoded with ffmpeg. The capture scripts are not part of the repository.
- The SQLite comparison and timings used throwaway scripts outside the repository.
- Rows imported through the app before this run are kept outside the project in `../imported-data-backup-2026-12-24/`, not in this commit.
