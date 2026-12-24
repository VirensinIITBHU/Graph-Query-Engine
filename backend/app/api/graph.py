from typing import Literal

from fastapi import APIRouter, HTTPException

from app.db import read_session

router = APIRouter()


@router.get("/graph")
def get_graph():
    """The whole graph: every node (with analytics fields) and every relationship."""
    with read_session() as session:
        nodes = [
            {
                "id": r["id"],
                "label": r["label"],
                "name": r["name"],
                "status": r["status"],
                "pagerank_score": r["pagerank"],
                "community_id": r["community"],
                "degree_centrality": r["degree"],
            }
            for r in session.run(
                """
                MATCH (n) WHERE n.id IS NOT NULL
                RETURN n.id AS id, labels(n)[0] AS label, n.name AS name,
                       coalesce(n.flowStatus, n.status, n.kind) AS status, n.pagerank_score AS pagerank,
                       n.community_id AS community, n.degree_centrality AS degree
                """
            )
        ]
        links = [
            {"source": r["source"], "target": r["target"], "type": r["type"]}
            for r in session.run(
                """
                MATCH (a)-[r]->(b) WHERE a.id IS NOT NULL AND b.id IS NOT NULL
                RETURN a.id AS source, b.id AS target, type(r) AS type
                """
            )
        ]
    return {"nodes": nodes, "links": links}


@router.get("/node/{node_id}")
def get_node(node_id: str):
    """One node's properties and everything directly connected to it, for the detail panel."""
    with read_session() as session:
        head = session.run(
            "MATCH (n {id: $id}) RETURN labels(n)[0] AS label, properties(n) AS props LIMIT 1",
            id=node_id,
        ).single()
        if head is None:
            raise HTTPException(status_code=404, detail=f"No node with id {node_id}.")

        neighbours = [
            {
                "relationship": r["relationship"],
                "direction": "out" if r["outgoing"] else "in",
                "id": r["id"],
                "label": r["label"],
                "name": r["name"],
            }
            for r in session.run(
                """
                MATCH (n {id: $id})-[r]-(m) WHERE m.id IS NOT NULL
                RETURN type(r) AS relationship, startNode(r) = n AS outgoing,
                       m.id AS id, labels(m)[0] AS label, m.name AS name
                ORDER BY label, id LIMIT 200
                """,
                id=node_id,
            )
        ]

    analytics_keys = {"pagerank_score", "degree_centrality", "community_id", "wcc_component_id", "dataVersion"}
    props = {k: v for k, v in head["props"].items() if k not in analytics_keys}
    return {
        "id": node_id,
        "label": head["label"],
        "name": head["props"].get("name"),
        "properties": props,
        "analytics": {
            "pagerank_score": head["props"].get("pagerank_score"),
            "degree_centrality": head["props"].get("degree_centrality"),
            "community_id": head["props"].get("community_id"),
            "wcc_component_id": head["props"].get("wcc_component_id"),
        },
        "neighbours": neighbours,
    }


FlowStatus = Literal["no_delivery", "not_invoiced", "invoice_cancelled", "invoiced"]


@router.get("/overview")
def get_overview():
    """How many orders reached each stage, and how many stopped in each state, with their value."""
    with read_session() as session:
        rows = session.run(
            """
            MATCH (so:SalesOrder)
            RETURN so.flowStatus AS status, count(so) AS orders, round(sum(so.totalNetAmount), 2) AS amount
            """
        ).data()
        goods_issued = session.run(
            """
            MATCH (d:Delivery)-[:FULFILLS]->(so:SalesOrder) WHERE d.actualGoodsMovementDate IS NOT NULL
            RETURN count(DISTINCT so) AS n
            """
        ).single()["n"]

    by_status = {r["status"]: r for r in rows}

    def total(*statuses: str) -> dict:
        found = [by_status[s] for s in statuses if s in by_status]
        return {"orders": sum(r["orders"] for r in found), "amount": round(sum(r["amount"] for r in found), 2)}

    return {
        "stages": {
            "ordered": total("no_delivery", "not_invoiced", "invoice_cancelled", "invoiced"),
            "delivery": total("not_invoiced", "invoice_cancelled", "invoiced"),
            "invoice": total("invoice_cancelled", "invoiced"),
            "valid": total("invoiced"),
        },
        "statuses": {s: total(s) for s in ("no_delivery", "not_invoiced", "invoice_cancelled", "invoiced")},
        "goods_issued": goods_issued,
        "currency": "INR",
    }


@router.get("/orders")
def list_orders(status: FlowStatus | None = None):
    """Sales orders, largest first, optionally only those in one state."""
    with read_session() as session:
        return session.run(
            """
            MATCH (so:SalesOrder)
            WHERE $status IS NULL OR so.flowStatus = $status
            OPTIONAL MATCH (c:Customer)-[:PLACED]->(so)
            RETURN so.id AS id, coalesce(c.name, so.soldToParty) AS customer, so.totalNetAmount AS amount, so.flowStatus AS status,
                   left(so.creationDate, 10) AS date
            ORDER BY amount DESC, id
            """,
            status=status,
        ).data()


def journey_events(row: dict) -> list[dict]:
    """The dated things that happened to one order, in the order they happened."""
    events = [{"kind": "ordered", "date": row["created"], "id": row["order"], "amount": row["amount"]}]
    for d in row["deliveries"]:
        events.append({"kind": "delivery_created", "date": d["created"], "id": d["id"], "amount": None})
        if d["goodsIssued"]:
            events.append({"kind": "goods_issued", "date": d["goodsIssued"], "id": d["id"], "amount": None})
    for b in row["billing"]:
        # A cancellation copies the invoice's billing date, so only its creation date says when it happened.
        kind = "invoice_cancelled" if b["kind"] == "cancellation" else "invoiced"
        events.append({"kind": kind, "date": b["created"], "id": b["id"], "amount": b["amount"]})
        if kind == "invoiced" and b["journal"]:
            events.append({"kind": "posted", "date": b["created"], "id": b["journal"], "amount": b["amount"]})
    order = ["ordered", "delivery_created", "goods_issued", "invoiced", "posted", "invoice_cancelled"]
    for e in events:
        e["date"] = (e["date"] or "")[:10] or None
    return sorted(events, key=lambda e: (e["date"] or "9999", order.index(e["kind"])))


@router.get("/order/{order_id}/journey")
def get_order_journey(order_id: str):
    """What happened to one sales order, step by step, and where it stands now."""
    with read_session() as session:
        record = session.run(
            """
            MATCH (so:SalesOrder {id: $id})
            OPTIONAL MATCH (c:Customer)-[:PLACED]->(so)
            RETURN so.id AS order, so.totalNetAmount AS amount, so.creationDate AS created,
                   so.flowStatus AS flow_status, so.soldToParty AS customer_id,
                   coalesce(c.name, so.soldToParty) AS customer,
                   [(so)-[r:CONTAINS]->(p:Product) | {id: p.id, name: coalesce(p.name, p.id), quantity: r.quantity}] AS products,
                   [(d:Delivery)-[:FULFILLS]->(so) |
                       {id: d.id, created: d.creationDate, goodsIssued: d.actualGoodsMovementDate}] AS deliveries,
                   [(b:BillingDocument)-[:BILLED_FOR]->(:Delivery)-[:FULFILLS]->(so) |
                       {id: b.id, kind: b.kind, created: b.creationDate, amount: b.totalNetAmount,
                        journal: head([(b)-[:POSTED_TO]->(j:JournalEntry) | j.id])}] AS billing
            """,
            id=order_id,
        ).single()
    if record is None:
        raise HTTPException(status_code=404, detail=f"No sales order with id {order_id}.")
    row = record.data()
    return {
        "order": row["order"],
        "amount": row["amount"],
        "customer": {"id": row["customer_id"], "name": row["customer"]},
        "products": row["products"],
        "flow_status": row["flow_status"],
        "events": journey_events(row),
    }
