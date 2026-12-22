"""
Regression tests for the chat API. Needs the backend running on localhost:8000.

Run from the backend folder:  python3 -m unittest tests.test_chat_queries -v
"""
import json
import os
import unittest
import urllib.request

API = os.getenv("API_URL", "http://localhost:8000")
# Verified directly in Neo4j: the only sales orders with a delivery and no billing document.
EXPECTED_BROKEN_ORDERS = {"740506", "740507", "740508"}
# Orders that look broken in a naive query but are billed through their delivery.
NOT_BROKEN = {"740509", "740545"}


def setUpModule():
    """Skip the whole module when the backend is not running."""
    try:
        urllib.request.urlopen(f"{API}/api/health", timeout=5).read()
    except Exception as exc:
        raise unittest.SkipTest(f"backend not reachable at {API}: {exc}")


def ask(question: str, session: str) -> dict:
    body = json.dumps({"query": question, "session_id": session}).encode()
    req = urllib.request.Request(
        f"{API}/api/chat", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        # The model's daily quota is not a failure of this code: skip instead.
        if exc.code == 429:
            raise unittest.SkipTest("model rate limit reached; re-run later")
        raise


class BrokenFlowQuery(unittest.TestCase):
    def test_delivered_but_not_billed_orders(self):
        answer = ask(
            "Find Sales Orders that have a Delivery, but do NOT have a Billing Document attached to them.",
            "test-broken-flow",
        )
        found = set(answer["highlighted_nodes"])
        for order in EXPECTED_BROKEN_ORDERS:
            self.assertIn(order, found, f"missing broken order {order}")
        for order in NOT_BROKEN:
            self.assertNotIn(order, found, f"order {order} is billed, should not be listed")
        self.assertNotIn("many more", answer["text"].lower())
        self.assertNotIn("no information", answer["text"].lower())



# Ground truth, each checked directly in Neo4j.
OFF_TOPIC_REPLY = "This system is designed to answer questions related to the provided dataset only."


class KnownAnswers(unittest.TestCase):
    def test_total_sales_orders(self):
        answer = ask("How many sales orders are there?", "test-total-orders")
        self.assertIn("100", answer["text"])

    def test_orders_for_one_customer(self):
        answer = ask("How many sales orders did customer 320000083 place?", "test-customer-orders")
        self.assertIn("72", answer["text"])

    def test_full_flow_for_one_order(self):
        answer = ask("Trace the full order-to-cash flow for sales order 740543.", "test-trace-740543")
        found = set(answer["highlighted_nodes"])
        for node in ("80754575", "90628265", "9400123662"):
            self.assertIn(node, found, f"flow for 740543 is missing {node}")

    def test_orders_containing_a_product(self):
        answer = ask(
            "How many sales orders contain product S8907367039280?", "test-product-orders"
        )
        self.assertIn("11", answer["text"])

    def test_products_on_most_billing_documents(self):
        # Ground truth: two products tie at 22 billing documents each.
        answer = ask("Which products are associated with the highest number of billing documents?", "test-product-billing")
        self.assertIn("S8907367039280", answer["highlighted_nodes"])
        self.assertIn("S8907367008620", answer["highlighted_nodes"])
        self.assertIn("22", answer["text"])

    def test_guardrail_blocks_off_topic(self):
        answer = ask("Can you write a creative poem about supply chains?", "test-guardrail")
        self.assertEqual(answer["text"], OFF_TOPIC_REPLY)
        self.assertIsNone(answer["cypher"])

if __name__ == "__main__":
    unittest.main()
