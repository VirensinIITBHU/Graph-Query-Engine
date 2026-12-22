"""
Data checks against the seeded Neo4j graph. Skipped automatically when the database is not reachable.

Run from the backend folder (with NEO4J_* set in the environment or .env):
  python3 -m unittest tests.test_data -v
"""
import unittest

from dotenv import load_dotenv

load_dotenv()

from app.db import close_all, read_session  # noqa: E402


def scalar(query: str):
    with read_session() as session:
        return session.run(query).single()[0]


class SeededGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            scalar("RETURN 1")
        except Exception as exc:
            raise unittest.SkipTest(f"database not reachable: {exc}")

    @classmethod
    def tearDownClass(cls):
        close_all()

    def test_entity_counts(self):
        expected = {
            "SalesOrder": 100, "Delivery": 86, "BillingDocument": 163,
            "JournalEntry": 123, "Product": 69, "Customer": 8, "Plant": 5,
        }
        for label, count in expected.items():
            with self.subTest(label=label):
                self.assertEqual(scalar(f"MATCH (n:{label}) RETURN count(n)"), count)

    def test_billing_links_to_products(self):
        self.assertEqual(scalar("MATCH ()-[r:BILLS_PRODUCT]->() RETURN count(r)"), 245)

    def test_invoices_and_cancellations_are_told_apart(self):
        count = "MATCH (b:BillingDocument {kind: '%s'}) RETURN count(b)"
        self.assertEqual(scalar(count % "invoice"), 83)
        self.assertEqual(scalar(count % "cancellation"), 80)
        self.assertEqual(scalar("MATCH (b:BillingDocument {status: 'valid'}) RETURN count(b)"), 3)
        self.assertEqual(scalar("MATCH (:BillingDocument {kind: 'cancellation'})-[r:CANCELS]->"
                                "(:BillingDocument {status: 'cancelled'}) RETURN count(r)"), 80)

    def test_flow_status_split(self):
        with read_session() as session:
            rows = session.run("MATCH (so:SalesOrder) RETURN so.flowStatus AS s, count(so) AS n").data()
        self.assertEqual({r["s"]: r["n"] for r in rows},
                         {"no_delivery": 14, "not_invoiced": 3, "invoice_cancelled": 80, "invoiced": 3})

    def test_flow_status_matches_the_links(self):
        self.assertEqual(scalar(
            "MATCH (so:SalesOrder {flowStatus: 'no_delivery'}) WHERE (so)<-[:FULFILLS]-() RETURN count(so)"), 0)
        self.assertEqual(scalar(
            "MATCH (so:SalesOrder {flowStatus: 'not_invoiced'})<-[:FULFILLS]-(d) WHERE (d)<-[:BILLED_FOR]-() RETURN count(so)"), 0)

    def test_money_is_numeric(self):
        self.assertAlmostEqual(scalar("MATCH (so:SalesOrder) RETURN sum(so.totalNetAmount)"), 70878.31, places=2)
        self.assertEqual(scalar("MATCH (so:SalesOrder) RETURN so.id ORDER BY so.totalNetAmount DESC LIMIT 1"), "740507")

    def test_customers_and_products_have_names(self):
        self.assertEqual(scalar("MATCH (n) WHERE (n:Customer OR n:Product OR n:Plant) AND n.name IS NULL RETURN count(n)"), 0)

    def test_connections_match_the_real_links(self):
        self.assertEqual(scalar("MATCH (n) WHERE n.id IS NOT NULL AND n.degree_centrality <> COUNT {(n)--()} RETURN count(n)"), 0)

    def test_every_verified_query_runs_and_returns_known_names(self):
        from app.agents.guards import unknown_names
        from app.agents.verified_queries import QUERIES
        samples = {"SalesOrder": "740549", "Customer": "320000083", "Product": "S8907367039280", "count": 5}
        for name, q in QUERIES.items():
            with self.subTest(name), read_session() as session:
                params = {k: kind[0] if isinstance(kind, list) else samples[kind] for k, kind in q.params.items()}
                result = session.run(q.cypher, params)
                rows = result.data()
                self.assertIsNone(unknown_names(result.consume().notifications))
                if name != "split_deliveries":  # there are none in this data
                    self.assertTrue(rows)
                if q.chart:
                    self.assertTrue(set(q.chart) <= set(rows[0]))

    def test_analytics_present_on_every_sales_order(self):
        self.assertEqual(
            scalar("MATCH (so:SalesOrder) WHERE so.pagerank_score IS NOT NULL AND so.community_id IS NOT NULL "
                   "AND so.degree_centrality IS NOT NULL AND so.wcc_component_id IS NOT NULL RETURN count(so)"),
            100,
        )

    def test_read_only_account_cannot_write(self):
        from neo4j.exceptions import ClientError
        with read_session() as session:
            with self.assertRaises(ClientError):
                session.run("CREATE (:ShouldNotExist)").consume()


if __name__ == "__main__":
    unittest.main()
