# User guide

The same guide is in the app (**Guide** button, top right).

## What this is

It shows what happened to a set of sales orders (100 in the sample data), and answers questions about them. The **Overview** tab shows how many orders reached each step and where the others stopped. The **chat** answers questions in English, Hindi or Hinglish. The **Network** tab is optional: it draws the same records as connected dots.

## The life of an order

Order **740543** is one of only 3 orders whose invoice is still valid:

1. 2 April 2025: Nguyen-Davis places order `740543` for ₹245.9.
2. 7 April: delivery `80754575` is created. The goods leave the warehouse on 29 April.
3. 9 May: invoice `90628265` is created and entered in the accounts as `9400123662`.

Most orders end differently: 80 were invoiced and then had that invoice cancelled in July. Click any order in the Overview and press **Replay** to watch its story.

## Questions to try

These were checked against the sample data; adding data changes some results. The wording may vary; the facts should match.

| Question | Expected result |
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

## Adding data

- Press **Add data** and choose a JSON or CSV file, or paste text. You see a check and a preview before anything is saved.
- A row whose ID already exists updates that record. Files can arrive in any order; links appear once both records are there.
- If one row has a problem, nothing is saved, and you are told which row to fix.
- Open pages pick up new data within about 10 seconds.

## Can I trust an answer?

- **Verified query**: the answer used a query that was written and tested by hand.
- **AI-written query**: the AI wrote a new query for your question. Look at it more carefully.
- IDs and numbers in the answer are checked against the rows the query returned. This catches invented figures, not every wrong sentence.
- Charts and "See all rows" come straight from the database, never from the AI's text.
- "How I got this" shows the exact query.

## Reading the network

- Each dot is a record and each line is a link. Colour shows the type; see the legend.
- A white outline means used in the last answer; yellow is the record you clicked. Click a dot or its name for details; zoom in to see more names. **Show all** brings back the full network.
- Click a dot for its details, or find a record by ID or name in the search box.
- Bigger circles are more influential in the network.

## Limits

- The data shows invoices and cancellations, but no customer payments and no stock levels.
- The AI can misread a question. If an answer looks odd, check the query.
- Follow-up memory is lost when the backend restarts.
- Voice input needs a browser that supports it. Use the EN / हिं button to choose the language.
