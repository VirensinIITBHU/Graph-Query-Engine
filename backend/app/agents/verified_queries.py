"""
Hand-written queries for the questions people ask most. The model only picks one and fills in its
parameters, so these answers cannot be spoiled by a badly written query.

Pure data and parsing: no LLM or database imports.
"""
import json
from dataclasses import dataclass, field

FLOW_STATUSES = ["no_delivery", "not_invoiced", "invoice_cancelled", "invoiced"]
INVOICE_STATUSES = ["valid", "cancelled"]
RECORD_TYPES = ["Customer", "Product", "SalesOrder", "Delivery", "BillingDocument", "JournalEntry", "Plant"]
MAX_ROWS = 200


@dataclass(frozen=True)
class VerifiedQuery:
    description: str  # when to pick it, for the router
    fact: str         # what its rows are, for the writer of the answer
    cypher: str
    # name -> kind: "SalesOrder"/"Customer"/"Product" (a record), a list of allowed words, or "count"
    params: dict = field(default_factory=dict)
    chart: tuple[str, str] | None = None  # (label column, number column)


QUERIES: dict[str, VerifiedQuery] = {
    "order_flow": VerifiedQuery(
        "everything about ONE sales order: customer, delivery, invoice, invoice amount, cancellation, journal entry, status",
        "The full history of sales order {order}. Orders themselves are never cancelled, only invoices.",
        """MATCH (so:SalesOrder {id: $order})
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
LIMIT 200""",
        {"order": "SalesOrder"},
    ),
    "orders_by_status": VerifiedQuery(
        "list or count the orders in one state. no_delivery = never delivered; not_invoiced = delivered but never "
        "invoiced/billed; invoice_cancelled = invoiced, then the invoice was cancelled; invoiced = has a valid invoice",
        "There are {rows} sales orders that {status}. Every row is one of them.",
        """MATCH (c:Customer)-[:PLACED]->(so:SalesOrder {flowStatus: $status})
OPTIONAL MATCH (d:Delivery)-[:FULFILLS]->(so)
RETURN so.id AS salesOrder, c.name AS customerName, d.id AS delivery, so.totalNetAmount AS amount
ORDER BY amount DESC LIMIT 200""",
        {"status": FLOW_STATUSES},
    ),
    "status_summary": VerifiedQuery(
        "how many orders, and what value, are in each state; an overview of where orders stop or break",
        "Every sales order, grouped by where it stands now, biggest group first. Every group except the one with a "
        "valid invoice is a place where orders got stuck; the first is the biggest problem. Orders themselves are never cancelled, only invoices.",
        """MATCH (so:SalesOrder)
RETURN so.flowStatus AS status, count(so) AS orders, round(sum(so.totalNetAmount), 2) AS amount
ORDER BY orders DESC LIMIT 200""",
        chart=("status", "orders"),
    ),
    "order_value": VerifiedQuery(
        "total, average, smallest and largest value of ALL sales orders together",
        "Value figures over all sales orders in the dataset, in INR.",
        """MATCH (so:SalesOrder)
RETURN count(so) AS orders, round(sum(so.totalNetAmount), 2) AS totalValue, round(avg(so.totalNetAmount), 2) AS averageValue,
       min(so.totalNetAmount) AS smallest, max(so.totalNetAmount) AS largest
LIMIT 200""",
    ),
    "customer_orders": VerifiedQuery(
        "list or count the orders placed by ONE customer",
        "Customer {customer} placed {rows} sales orders. Every row is one of them.",
        """MATCH (c:Customer {id: $customer})-[:PLACED]->(so:SalesOrder)
RETURN so.id AS salesOrder, c.id AS customer, c.name AS customerName, so.flowStatus AS status, so.totalNetAmount AS amount
ORDER BY amount DESC LIMIT 200""",
        {"customer": "Customer"},
    ),
    "top_customers": VerifiedQuery(
        "customers ranked by number of orders, with their total order value",
        "Customers ranked by number of sales orders placed, highest first.",
        """MATCH (c:Customer)-[:PLACED]->(so:SalesOrder)
RETURN c.id AS customer, c.name AS customerName, count(so) AS orders, round(sum(so.totalNetAmount), 2) AS amount
ORDER BY orders DESC, amount DESC LIMIT $limit""",
        {"limit": "count"}, chart=("customerName", "orders"),
    ),
    "top_customers_by_value": VerifiedQuery(
        "customers ranked by total order value (money)",
        "Customers ranked by the total value of their sales orders, highest first.",
        """MATCH (c:Customer)-[:PLACED]->(so:SalesOrder)
RETURN c.id AS customer, c.name AS customerName, round(sum(so.totalNetAmount), 2) AS amount, count(so) AS orders
ORDER BY amount DESC LIMIT $limit""",
        {"limit": "count"}, chart=("customerName", "amount"),
    ),
    "top_products_by_invoices": VerifiedQuery(
        "products ranked by number of invoices / billing documents (cancellation documents are not counted twice)",
        "Products ranked by number of invoices, highest first. stillValid is how many of those invoices were not cancelled.",
        """MATCH (i:BillingDocument {kind: 'invoice'})-[:BILLS_PRODUCT]->(p:Product)
RETURN p.id AS product, p.name AS productName, count(DISTINCT i) AS invoices,
       count(DISTINCT CASE WHEN i.status = 'valid' THEN i END) AS stillValid
ORDER BY invoices DESC, product LIMIT $limit""",
        {"limit": "count"}, chart=("productName", "invoices"),
    ),
    "top_products_by_orders": VerifiedQuery(
        "products ranked by number of sales orders containing them (most ordered, best selling)",
        "Products ranked by number of sales orders containing them, highest first.",
        """MATCH (so:SalesOrder)-[r:CONTAINS]->(p:Product)
RETURN p.id AS product, p.name AS productName, count(so) AS orders, round(sum(r.amount), 2) AS amount
ORDER BY orders DESC, amount DESC LIMIT $limit""",
        {"limit": "count"}, chart=("productName", "orders"),
    ),
    "product_orders": VerifiedQuery(
        "list or count the sales orders that contain ONE product",
        "Product {product} is on {rows} sales orders. Every row is one of them.",
        """MATCH (so:SalesOrder)-[r:CONTAINS]->(p:Product {id: $product})
RETURN so.id AS salesOrder, p.id AS product, p.name AS productName, r.quantity AS quantity, r.amount AS amount
ORDER BY amount DESC LIMIT 200""",
        {"product": "Product"},
    ),
    "largest_orders": VerifiedQuery(
        "sales orders ranked by value, largest first",
        "The top {rows} of all sales orders, ranked by value, largest first. Other, smaller orders exist.",
        """MATCH (c:Customer)-[:PLACED]->(so:SalesOrder)
RETURN so.id AS salesOrder, c.name AS customerName, so.totalNetAmount AS amount, so.flowStatus AS status
ORDER BY amount DESC LIMIT $limit""",
        {"limit": "count"}, chart=("salesOrder", "amount"),
    ),
    "record_counts": VerifiedQuery(
        "how many sales orders, customers, products, deliveries, invoices, cancellations or plants there are in total",
        "The total number of records of each type in the whole dataset.",
        """MATCH (n)
WITH CASE WHEN n.kind = 'invoice' THEN 'Invoice' WHEN n.kind = 'cancellation' THEN 'Invoice cancellation'
          ELSE labels(n)[0] END AS recordType
RETURN recordType, count(*) AS total ORDER BY total DESC LIMIT 200""",
        chart=("recordType", "total"),
    ),
    "invoices_by_status": VerifiedQuery(
        "list or count invoices that are still valid, or that were cancelled",
        "There are {rows} invoices that are {status}. Every row is one of them.",
        """MATCH (i:BillingDocument {kind: 'invoice', status: $status})
OPTIONAL MATCH (i)-[:BILLED_FOR]->(:Delivery)-[:FULFILLS]->(so:SalesOrder)
OPTIONAL MATCH (x:BillingDocument)-[:CANCELS]->(i)
RETURN DISTINCT i.id AS invoice, so.id AS salesOrder, i.totalNetAmount AS amount, x.id AS cancellationDocument,
       left(x.creationDate, 10) AS cancelledOn
ORDER BY amount DESC LIMIT 200""",
        {"status": INVOICE_STATUSES},
    ),
    "split_deliveries": VerifiedQuery(
        "deliveries that were invoiced more than once",
        "There are {rows} deliveries that were invoiced more than once. Every row is one of them.",
        """MATCH (d:Delivery)<-[:BILLED_FOR]-(i:BillingDocument {kind: 'invoice'})
WITH d, count(DISTINCT i) AS invoices WHERE invoices > 1
RETURN d.id AS delivery, invoices ORDER BY invoices DESC LIMIT 200""",
    ),
    "most_connected": VerifiedQuery(
        "records of ONE type with the most direct links: bottlenecks, hubs, most connected, most influential",
        "{recordType} records ranked by number of direct links, highest first.",
        """MATCH (n) WHERE labels(n)[0] = $recordType
RETURN n.id AS id, n.name AS name, toInteger(n.degree_centrality) AS connections, round(n.pagerank_score, 2) AS influence
ORDER BY connections DESC, influence DESC LIMIT $limit""",
        {"recordType": RECORD_TYPES, "limit": "count"}, chart=("id", "connections"),
    ),
    "deliveries_by_plant": VerifiedQuery(
        "plants / warehouses ranked by number of deliveries shipped from them",
        "Plants ranked by number of deliveries shipped from them, highest first.",
        """MATCH (d:Delivery)-[:SHIPS_FROM]->(p:Plant)
RETURN p.id AS plant, p.name AS plantName, count(d) AS deliveries ORDER BY deliveries DESC LIMIT 200""",
        chart=("plantName", "deliveries"),
    ),
}


# Status codes in plain words, so nobody (the model included) has to guess what a code means.
STATUS_WORDS = {
    "no_delivery": "have no delivery yet",
    "not_invoiced": "have a delivery but were never invoiced",
    "invoice_cancelled": "were invoiced, but the invoice was cancelled later",
    "invoiced": "have a valid invoice",
    "valid": "still valid",
    "cancelled": "cancelled",
}


STATUS_LABELS = {
    "no_delivery": "no delivery yet",
    "not_invoiced": "delivery created, never invoiced",
    "invoice_cancelled": "invoiced, then the invoice was cancelled",
    "invoiced": "valid invoice",
}


def describe_result(name: str, params: dict, rows: int) -> str:
    """One true sentence about what a verified query returned."""
    values = {k: STATUS_WORDS.get(v, v) if k == "status" else v for k, v in params.items()}
    return QUERIES[name].fact.format(rows=rows, **values)


def key_figure(name: str, rows: list[dict]) -> float | None:
    """
    The number an answer must not leave out: how long a list is when only part of it gets quoted,
    or the winning figure of a ranking.
    """
    query = QUERIES[name]
    if "{rows}" in query.fact and "limit" not in query.params and len(rows) > 5:
        return len(rows)
    if "limit" in query.params and query.chart and rows:
        return rows[0].get(query.chart[1])
    return None


def in_plain_words(rows: list[dict]) -> list[dict]:
    """Rows with status codes spelled out, for the model to read."""
    return [
        {k: STATUS_LABELS.get(v, v) if k.lower().endswith("status") and isinstance(v, str) else v for k, v in r.items()}
        for r in rows
    ]


def describe_all() -> str:
    """The catalogue as shown to the model."""
    lines = []
    for name, q in QUERIES.items():
        params = []
        for key, kind in q.params.items():
            if isinstance(kind, list):
                params.append(f'"{key}": one of {", ".join(kind)}')
            elif kind == "count":
                params.append(f'"{key}": whole number, default 10')
            else:
                params.append(f'"{key}": the {kind} ID or name')
        lines.append(f"- {name} ({'; '.join(params) or 'no parameters'}): {q.description}")
    return "\n".join(lines)


@dataclass
class Route:
    in_domain: bool = True
    language: str = "en"
    query: str | None = None
    params: dict = field(default_factory=dict)


def detect_language(question: str, claimed: str) -> str:
    if any("\u0900" <= ch <= "\u097f" for ch in question):
        return "hi"
    return "hinglish" if claimed in ("hinglish", "hi") else "en"


def parse_route(reply: str, question: str) -> Route | None:
    """Read the model's routing JSON. None when it is unusable."""
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(reply[start:end + 1])
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("in_domain"), bool):
        return None
    name = data.get("query")
    params = data.get("params")
    return Route(
        in_domain=data["in_domain"],
        language=detect_language(question, str(data.get("language", "en"))),
        query=name if isinstance(name, str) and name in QUERIES else None,
        params=params if isinstance(params, dict) else {},
    )


class UnknownRecord(Exception):
    def __init__(self, value: str):
        super().__init__(value)
        self.value = value


def resolve_params(name: str, params: dict, labels: dict[str, str], names: dict[str, str]) -> dict | None:
    """
    Check the parameters the model filled in against real records.
    None: the query does not fit, so write one instead. UnknownRecord: the ID is not in the data.
    """
    resolved = {}
    for key, kind in QUERIES[name].params.items():
        value = params.get(key)
        if kind == "count":
            try:
                resolved[key] = min(max(int(value), 1), 50)
            except (TypeError, ValueError):
                resolved[key] = 10
        elif isinstance(kind, list):
            if value not in kind:
                return None
            resolved[key] = value
        else:
            text = str(value or "").strip()
            if not text:
                return None
            if labels.get(text) == kind:
                resolved[key] = text
                continue
            if text in labels:  # a real record of another type
                return None
            matches = [i for i, n in names.items() if labels.get(i) == kind and text.lower() in n.lower()]
            if len(matches) == 1:
                resolved[key] = matches[0]
            elif matches:
                return None
            else:
                raise UnknownRecord(text)
    return resolved


def readable(cypher: str, params: dict) -> str:
    """The query with its values filled in, for display."""
    for key, value in params.items():
        cypher = cypher.replace(f"${key}", str(value) if isinstance(value, int) else f"'{value}'")
    return cypher
