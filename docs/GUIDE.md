# User guide

The same guide is available in the app (**Guide** button, top right).

## What this is

It answers questions about a sales dataset: customers, sales orders, deliveries, billing documents, journal entries and products. The data is stored as a graph, so a question like "was this order billed?" becomes a walk along the links. Type a question in plain English. The app writes a read-only database query, runs it, and explains the result.

## The order-to-cash chain

Every order moves through the same steps. Sales order **740543** is a real example:

1. Customer `320000082` places sales order `740543`.
2. The goods ship as delivery `80754575`.
3. The delivery is invoiced as billing document `90628265` (net amount 245.9).
4. The invoice is posted to accounting as journal entry `9400123662`.

A broken flow is any step that never happened, for example a delivery that was never billed.

## Questions to try

These were checked against the data. Your answers should match:

| Question | Expected result |
|---|---|
| How many sales orders are there? | 100 |
| How many sales orders did customer 320000083 place? | 72 |
| Find sales orders that have a delivery but no billing document. | 3 orders: 740506, 740507, 740508 |
| Which products are on the most billing documents? | S8907367039280 and S8907367008620, 22 each (a tie) |
| Trace the full order-to-cash flow for sales order 740543. | Delivery 80754575, billing 90628265, journal 9400123662 |
| And what was its billing document amount? | 245.9 (a follow-up: it remembers the last order) |
| Write a poem about supply chains. | Refused: only dataset questions are answered |

## Reading the graph

- **Colour** shows the type of record. The legend is in the bottom-left corner.
- **Red** nodes are the ones the last answer used. Click **Show in graph** under an answer to highlight them again.
- **Click** any node to open its details: properties, analytics, and everything it is connected to. Click a connected node to move to it.
- **Bigger circles** are more influential in the network (PageRank).
- Use the **search box** to find an ID, and the **type buttons** to hide record types.

## "How I got this"

Under each answer, the query that produced it is shown, with the number of rows it returned. The answer is written from those rows only. A **partial result** label means the query reached its row limit, so the list may be incomplete.

## Limits

- The language model can misread a question. Check the query under "How I got this".
- Every answer comes from the stored data only.
- The dataset is one connected network, so "disconnected islands" finds none.
- Follow-up memory lasts for the current chat and until the backend restarts.
