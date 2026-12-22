from app.db import get_admin_driver

# Raise this whenever the loaded data or its shape changes: bootstrap rebuilds graphs with an older version.
DATA_VERSION = 2

LABELS = ["Customer", "Product", "SalesOrder", "Delivery", "BillingDocument", "JournalEntry", "Plant"]

# The one definition of how far an order got. The overview, the journey, the chat and the tests all read this.
FLOW_STATUS_QUERY = """
MATCH (so:SalesOrder)
OPTIONAL MATCH (d:Delivery)-[:FULFILLS]->(so)
OPTIONAL MATCH (b:BillingDocument {kind: 'invoice'})-[:BILLED_FOR]->(d)
WITH so, count(DISTINCT d) AS deliveries, count(DISTINCT b) AS invoices,
     count(DISTINCT CASE WHEN b.status = 'valid' THEN b END) AS valid
SET so.flowStatus = CASE
    WHEN valid > 0 THEN 'invoiced'
    WHEN invoices > 0 THEN 'invoice_cancelled'
    WHEN deliveries > 0 THEN 'not_invoiced'
    ELSE 'no_delivery' END
"""


class GraphBuilder:
    def __init__(self):
        self.driver = get_admin_driver()

    def _run(self, query: str, **params):
        with self.driver.session() as session:
            session.run(query, **params).consume()

    def clear(self):
        """Remove this app's records. They are always fully recreated from the source files."""
        for label in LABELS:
            self._run(f"MATCH (n:{label}) DETACH DELETE n")

    def setup_constraints(self):
        for label in LABELS:
            self._run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE")

    def insert_nodes(self, label: str, id_field: str, rows: list):
        self._run(
            f"UNWIND $rows AS row MERGE (n:{label} {{id: row['{id_field}']}}) SET n += row", rows=rows
        )

    def set_customer_details(self, addresses: list):
        self._run("MATCH (c:Customer) SET c.name = c.businessPartnerFullName")
        self._run(
            "UNWIND $rows AS row MATCH (c:Customer {id: row.businessPartner}) "
            "SET c.city = row.cityName, c.region = row.region, c.country = row.country",
            rows=addresses,
        )

    def set_product_names(self, descriptions: list):
        self._run(
            "UNWIND $rows AS row MATCH (p:Product {id: row.product}) SET p.name = row.productDescription",
            rows=[r for r in descriptions if r.get("language") == "EN"],
        )

    def classify_billing(self):
        """
        In the source, type F2 is an invoice and type S1 is the document that cancels one.
        Counting both as "invoices" doubles the numbers, so they are told apart here.
        """
        self._run(
            """
            MATCH (b:BillingDocument)
            SET b.kind = CASE WHEN b.billingDocumentType = 'S1' THEN 'cancellation' ELSE 'invoice' END
            SET b.status = CASE WHEN b.kind = 'cancellation' THEN null
                                WHEN b.billingDocumentIsCancelled THEN 'cancelled' ELSE 'valid' END
            """
        )
        self._run(
            """
            MATCH (c:BillingDocument {kind: 'cancellation'})
            MATCH (i:BillingDocument {id: c.cancelledBillingDocument})
            MERGE (c)-[:CANCELS]->(i)
            """
        )

    def link_customer_to_order(self, rows: list):
        self._run(
            """
            UNWIND $rows AS row
            MATCH (c:Customer {id: row.soldToParty}) MATCH (o:SalesOrder {id: row.salesOrder})
            MERGE (c)-[:PLACED]->(o)
            """, rows=rows)

    def link_order_to_product(self, rows: list):
        self._run(
            """
            UNWIND $rows AS row
            MATCH (o:SalesOrder {id: row.salesOrder}) MATCH (p:Product {id: row.material})
            MERGE (o)-[r:CONTAINS]->(p)
            SET r.quantity = row.requestedQuantity, r.amount = row.netAmount
            """, rows=rows)

    def link_delivery_to_order(self, rows: list):
        self._run(
            """
            UNWIND $rows AS row
            MATCH (d:Delivery {id: row.deliveryDocument}) MATCH (o:SalesOrder {id: row.referenceSdDocument})
            MERGE (d)-[:FULFILLS]->(o)
            """, rows=rows)

    def link_delivery_to_plant(self, delivery_items: list, plants: list):
        """Only plants that a delivery ships from are loaded; the rest would be unconnected dots."""
        used = {r["plant"] for r in delivery_items if r.get("plant")}
        self.insert_nodes("Plant", "plant", [p for p in plants if p["plant"] in used])
        self._run("MATCH (p:Plant) SET p.name = p.plantName")
        self._run(
            """
            UNWIND $rows AS row
            MATCH (d:Delivery {id: row.deliveryDocument}) MATCH (p:Plant {id: row.plant})
            MERGE (d)-[:SHIPS_FROM]->(p)
            """, rows=delivery_items)

    def link_billing_items(self, rows: list):
        self._run(
            """
            UNWIND $rows AS row
            MATCH (b:BillingDocument {id: row.billingDocument}) MATCH (d:Delivery {id: row.referenceSdDocument})
            MERGE (b)-[:BILLED_FOR]->(d)
            """, rows=rows)
        self._run(
            """
            UNWIND $rows AS row
            MATCH (b:BillingDocument {id: row.billingDocument}) MATCH (p:Product {id: row.material})
            MERGE (b)-[r:BILLS_PRODUCT]->(p)
            SET r.quantity = row.billingQuantity, r.amount = row.netAmount
            """, rows=rows)

    def link_billing_to_accounting(self, rows: list):
        self._run(
            """
            UNWIND $rows AS row
            MATCH (b:BillingDocument {id: row.billingDocument}) MATCH (j:JournalEntry {id: row.accountingDocument})
            MERGE (b)-[:POSTED_TO]->(j)
            """, rows=rows)

    def set_flow_status(self):
        self._run(FLOW_STATUS_QUERY)

    def stamp_version(self):
        """Written last, so an interrupted load is redone. Kept on orders to avoid an extra node in counts."""
        self._run("MATCH (so:SalesOrder) SET so.dataVersion = $v", v=DATA_VERSION)

    def current_version(self) -> int | None:
        """Version of the loaded graph: None when empty, 0 when it predates versioning."""
        with self.driver.session() as session:
            row = session.run(
                "MATCH (so:SalesOrder) RETURN count(so) AS n, min(coalesce(so.dataVersion, 0)) AS v"
            ).single()
        return row["v"] if row["n"] else None
