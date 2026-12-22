# Supply Chain Context Graph

See what happened to every order in a sales dataset, and ask about it in English, Hindi or Hinglish. The data is stored as a **Neo4j graph**. For each question an LLM picks a tested query, or writes a new read-only one, and the answer is checked against the rows that query returned.

![The overview: of 100 orders, 86 have a delivery, 83 were invoiced and 3 invoices are still valid](docs/images/overview.jpg)

## What it does

- **Shows the story first.** Of 100 orders, 86 got a delivery, 83 were invoiced, and only 3 invoices are still valid. Click any step to see its orders, then replay an order's history by date.
- **Answers from the data.** Common questions use hand-written, tested queries. For anything else the model writes a query, and the answer says so.
- **Checks itself.** Every ID and number in an answer must appear in the rows; otherwise it is rewritten, or the rows are shown instead. Unknown IDs are reported, not guessed.
- **Shows its work.** Live progress while you wait, then the query, the full rows and, where it fits, a chart drawn from those rows.
- **Speaks your language.** English, Hindi and Hinglish, with voice input where the browser supports it.
- **Explores the network.** An optional 2D/3D view of all 554 records, focused on the ones behind the last answer.

![An answer's records in the network view](docs/images/network.jpg)

## Quick start

You need Docker and an [OpenRouter](https://openrouter.ai) API key. Your user must be able to run `docker` without `sudo` (`sudo usermod -aG docker $USER`, then log in again).

```bash
cp .env.example .env          # then put your OpenRouter key in LLM_API_KEY
make up                       # builds and starts everything; loads the graph on first run
```

Open **http://localhost:3000**. The first start takes a few minutes while images build and the graph loads (554 records, 1,050 links). Later starts are quick. After an update that changes the data model, `make up` rebuilds the graph by itself.

Useful commands:

| Command | What it does |
|---|---|
| `make up` / `make down` | start / stop (data is kept) |
| `make logs` | follow the backend log |
| `make seed FORCE_SEED=1` | reload the graph |
| `make reset` | stop and delete the database |
| `make test` | backend unit tests, data checks, frontend lint/types/tests/build |
| `make test-live` | end-to-end questions through the real model (uses API quota) |

## Choosing a model

The app works with any OpenAI-compatible endpoint. Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` in `.env`. Prices are per million tokens (input / output) on OpenRouter, checked when this was written:

| Model | Price | Notes |
|---|---|---|
| `openai/gpt-oss-20b` (default) | $0.03 / $0.13 | Cheapest option tried; run `make test-live` to check it on your data |
| `deepseek/deepseek-v4-flash-0731` | $0.06 / $0.18 | Pinned version; a good alternative |
| `openai/gpt-oss-120b` | $0.09 / $0.36 | Larger model, same family |
| Groq `openai/gpt-oss-120b` | free tier | Daily request limit (100/day); the app shows a clear message when it is reached |

A typical question takes two model calls, so a few cents buys a lot of questions.

## Questions to try

These were checked against the data. The test suite (`tests/test_chat_queries.py`) asserts most of them.

| Question | Expected |
|---|---|
| Where do orders get stuck? | 80 had their invoice cancelled, 14 have no delivery, 3 were never invoiced; 3 are fine |
| How many sales orders did customer 320000083 place? | 72 |
| Find orders that have a delivery but were never invoiced. | 740506, 740507 and 740508 |
| What is the total value of all sales orders? | ₹70,878.31 |
| Which products are on the most invoices? | S8907367039280 and S8907367008620, 11 each (a tie; all 22 invoices were cancelled) |
| Trace order 740543 from start to finish. | Delivery 80754575, invoice 90628265 (still valid), accounting entry 9400123662 |
| And what was its invoice amount? | 245.9 (a follow-up: it remembers the order) |
| कितने ऑर्डर के इनवॉइस रद्द हुए? | 80, answered in Hindi |
| Trace order 999999 | Told that it is not in the data |
| Write a poem about supply chains. | Refused: only dataset questions are answered |

## Architecture

```mermaid
flowchart LR
    UI["Next.js UI<br/>graph + chat"] -- "/api/chat/stream, /api/overview, /api/order, /api/graph" --> API["FastAPI"]
    API --> AG["LangGraph agent<br/>route → (write Cypher) → run → answer → check"]
    AG -- "LLM calls" --> LLM["OpenRouter / Groq<br/>(any OpenAI-compatible model)"]
    AG -- "READ-only session" --> DB[("Neo4j 5<br/>+ GDS, APOC")]
    API -- "READ-only account" --> DB
    SEED["seed job<br/>loads CSV/JSONL, runs GDS"] -- "admin account" --> DB
```

Details, design decisions and trade-offs are in [ARCHITECTURE.md](ARCHITECTURE.md). The user guide that appears in the app is also in [docs/GUIDE.md](docs/GUIDE.md).

## Repository layout

```
backend/
  app/
    api/          chat (plain and streaming), overview, orders, graph
    agents/       LangGraph agent, verified queries, query guards, answer check and charts
    services/     graph builder and GDS analytics used by the seed job
    db.py         shared Neo4j drivers (admin for seeding, read-only for the app)
  cli/            bootstrap (account + seed) and seed_db
  tests/          offline unit and mocked API tests, data checks, live question tests
frontend/
  src/app/        page and layout
  src/components/ overview, order replay, chat, network, guide
  src/lib/        API client, types, reducers and pure helpers (with unit tests)
sap-o2c-data/     the sample dataset (JSONL)
docker-compose.yml, Makefile, .github/workflows/ci.yml
```

## Security

- The web app and the agent use a **read-only database account**. Its queries also run in Neo4j's READ access mode, so the server refuses writes even if a query tried.
- Before running, every generated query is checked: write and procedure keywords are rejected (matched as whole words), and the query must start with a read clause. A `LIMIT` is added when missing.
- Neo4j **Community** Edition has no role-based permissions, so the read-only guarantee comes from the access mode and the query check, not from database roles. Enterprise Edition would allow a true read-only role.
- Secrets live in `.env` (git-ignored). Change the sample passwords in `.env.example` before using the stack anywhere other than your own machine.

## Limitations

- The data has no customer payments and no stock levels. The payments table only repeats the accounting entries, and all of its clearings come from cancellations.
- The answer check covers IDs and numbers. It cannot catch every wrong sentence, so the query and rows are always one click away.
- The language model can misread a question. Check the query under "How I got this".
- Chat history lives in the backend's memory: it is lost when the backend restarts.
- No login. This is a demo for one user, not a multi-user service.
- The model's free tier has a daily request limit.

## Data

The sample is 19 JSON Lines tables with SAP-style field names (sales orders, deliveries, billing, accounting). Its original source is not documented in this repository, so check the origin and license before reusing it. It is included so the project runs without any setup beyond an API key.
