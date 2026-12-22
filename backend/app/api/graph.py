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
                "pagerank_score": r["pagerank"],
                "community_id": r["community"],
                "degree_centrality": r["degree"],
            }
            for r in session.run(
                """
                MATCH (n) WHERE n.id IS NOT NULL
                RETURN n.id AS id, labels(n)[0] AS label, n.pagerank_score AS pagerank,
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
            }
            for r in session.run(
                """
                MATCH (n {id: $id})-[r]-(m) WHERE m.id IS NOT NULL
                RETURN type(r) AS relationship, startNode(r) = n AS outgoing,
                       m.id AS id, labels(m)[0] AS label
                ORDER BY label, id LIMIT 200
                """,
                id=node_id,
            )
        ]

    analytics_keys = {"pagerank_score", "degree_centrality", "community_id", "wcc_component_id"}
    props = {k: v for k, v in head["props"].items() if k not in analytics_keys}
    return {
        "id": node_id,
        "label": head["label"],
        "properties": props,
        "analytics": {
            "pagerank_score": head["props"].get("pagerank_score"),
            "degree_centrality": head["props"].get("degree_centrality"),
            "community_id": head["props"].get("community_id"),
            "wcc_component_id": head["props"].get("wcc_component_id"),
        },
        "neighbours": neighbours,
    }


STEPS = ["Customer", "Order", "Delivery", "Billing", "Accounting"]


@router.get("/order/{order_id}/journey")
def get_order_journey(order_id: str):
    """The steps of one sales order, in order: who ordered, what was ordered, shipped, billed and booked."""
    with read_session() as session:
        row = session.run(
            """
            MATCH (so:SalesOrder {id: $id})
            OPTIONAL MATCH (c:Customer)-[:PLACED]->(so)
            OPTIONAL MATCH (so)-[:CONTAINS]->(p:Product)
            OPTIONAL MATCH (d:Delivery)-[:FULFILLS]->(so)
            OPTIONAL MATCH (b:BillingDocument)-[:BILLED_FOR]->(d)
            OPTIONAL MATCH (b)-[:POSTED_TO]->(j:JournalEntry)
            RETURN so.id AS order, so.totalNetAmount AS amount, so.creationDate AS created,
                   collect(DISTINCT c.id) AS customers,
                   collect(DISTINCT p.id) AS products,
                   collect(DISTINCT d.id) AS deliveries,
                   collect(DISTINCT b.id) AS billings,
                   collect(DISTINCT j.id) AS journals
            """,
            id=order_id,
        ).single()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No sales order with id {order_id}.")

    steps = {
        "Customer": row["customers"],
        "Order": [row["order"]],
        "Delivery": row["deliveries"],
        "Billing": row["billings"],
        "Accounting": row["journals"],
    }
    missing = [name for name in STEPS if not steps[name]]
    return {
        "order": row["order"],
        "amount": row["amount"],
        "created": row["created"],
        "steps": [{"name": name, "ids": steps[name]} for name in STEPS],
        "products": row["products"],
        "complete": not missing,
        "stopped_at": missing[0] if missing else None,
    }
