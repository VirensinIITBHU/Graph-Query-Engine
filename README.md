# Supply Chain Context Graph

Ask questions about a sales dataset in plain English. The data (customers, sales orders, deliveries, billing documents, journal entries and products) is stored as a **Neo4j graph**. An LLM writes a read-only database query for each question, the app runs it, and the answer comes only from the rows that query returned. The matching records light up in an interactive graph.

![An answer with the matching orders highlighted in the graph](docs/images/broken-orders-answer.jpg)

## What it does

- **Answers from the data, not from memory.** Every answer shows the query it used, the number of rows, and a "partial result" warning when the query hit its row limit.
- **Highlights exactly what it used.** Nodes are lit only when the database returned them, and "Show in graph" brings the highlight back.
- **Explores the network.** Click any node for its properties, analytics (PageRank, connections, cluster) and neighbours. Search by ID, filter by record type, switch between 2D and 3D.
- **Follows up.** "And what was its billing amount?" resolves "its" to the order from the previous question.
- **Refuses off-topic questions.** A guard checks each question before any query runs.
- **Safe by construction.** Queries run as a read-only database account, and the server rejects anything that is not a plain read.

## Quick start

You need Docker and an [OpenRouter](https://openrouter.ai) API key. Your user must be able to run `docker` without `sudo` (`sudo usermod -aG docker $USER`, then log in again).

```bash
cp .env.example .env          # then put your OpenRouter key in LLM_API_KEY
make up                       # builds and starts everything; loads the graph on first run
```

Open **http://localhost:3000**. The first start takes a few minutes while images build and the graph loads (549 nodes, 884 relationships). Later starts are quick.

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

A typical question takes two or three model calls, so a few cents buys a lot of questions.

## Questions to try

These were checked against the data. The test suite (`tests/test_chat_queries.py`) asserts most of them.

| Question | Expected |
|---|---|
| How many sales orders are there? | 100 |
| How many sales orders did customer 320000083 place? | 72 |
| Find sales orders that have a delivery but no billing document. | 740506, 740507, 740508 |
| Which products are associated with the highest number of billing documents? | S8907367039280 and S8907367008620, 22 each (a tie) |
| Trace the full order-to-cash flow for sales order 740543. | Delivery 80754575, billing 90628265, journal 9400123662 |
| (follow-up) And what was its billing document amount? | 245.9 |
| Can you write a creative poem about supply chains? | Refused |

## Architecture

```mermaid
flowchart LR
    UI["Next.js UI<br/>graph + chat"] -- "/api/chat, /api/graph, /api/node/:id" --> API["FastAPI"]
    API --> AG["LangGraph agent<br/>guard → write Cypher → run → summarise"]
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
    api/          chat, graph and node endpoints
    agents/       LangGraph agent (workflow), pure guards (read-only check, limits, grounding)
    services/     graph builder and GDS analytics used by the seed job
    db.py         shared Neo4j drivers (admin for seeding, read-only for the app)
  cli/            bootstrap (account + seed) and seed_db
  tests/          offline unit and mocked API tests, data checks, live question tests
frontend/
  src/app/        page and layout
  src/components/ graph panel, chat panel, node details, guide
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

- The sample is one connected network, so "disconnected islands" finds none.
- The language model can misread a question. Check the query under "How I got this".
- Chat history lives in the backend's memory: it is lost when the backend restarts.
- No login. This is a demo for one user, not a multi-user service.
- The model's free tier has a daily request limit.

## Data

The sample is 19 JSON Lines tables with SAP-style field names (sales orders, deliveries, billing, accounting). Its original source is not documented in this repository, so check the origin and license before reusing it. It is included so the project runs without any setup beyond an API key.
