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
            "JournalEntry": 123, "Product": 69, "Customer": 8,
        }
        for label, count in expected.items():
            with self.subTest(label=label):
                self.assertEqual(scalar(f"MATCH (n:{label}) RETURN count(n)"), count)

    def test_billing_links_to_products(self):
        self.assertEqual(scalar("MATCH ()-[r:BILLS_PRODUCT]->() RETURN count(r)"), 245)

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
