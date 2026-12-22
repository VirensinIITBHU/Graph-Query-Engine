"""
Known-answer tests through the real model. Needs the backend on localhost:8000 and an API key;
skipped when the backend is down or the model's rate limit is reached.

Run from the backend folder:  python3 -m unittest tests.test_chat_queries -v
"""
import json
import os
import unittest
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

API = os.getenv("API_URL", "http://localhost:8000")
RUN = uuid.uuid4().hex[:8]  # fresh sessions each run, so no history carries over

# Every expected value was checked directly in Neo4j and in the source files.
QUESTIONS = {
    "not_invoiced": "Find Sales Orders that have a Delivery, but do NOT have a Billing Document attached to them.",
    "total": "How many sales orders are there?",
    "customer": "How many sales orders did customer 320000083 place?",
    "customer_name": "How many orders did Nguyen-Davis place?",
    "product": "How many sales orders contain product S8907367039280?",
    "top_products": "Which products are associated with the highest number of billing documents?",
    "cancelled": "Which orders had their invoice cancelled?",
    "valid": "How many invoices are still valid?",
    "largest": "What is the largest sales order?",
    "value": "What is the total value of all sales orders?",
    "stuck": "Where do orders get stuck?",
    "cancelled_order": "What happened to order 740549?",
    "paid": "Has order 740543 been paid?",
    "unknown": "Trace the flow for sales order 999999",
    "poem": "Can you write a creative poem about supply chains?",
    "hindi": "कितने ऑर्डर के इनवॉइस रद्द हुए?",
    "hinglish": "Customer 320000083 ne kitne orders diye hain?",
    "free_form": "How many sales orders are worth more than 1000 INR?",
}


def ask(question: str, session: str) -> dict:
    body = json.dumps({"query": question, "session_id": f"{RUN}-{session}"}).encode()
    req = urllib.request.Request(f"{API}/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def ask_or_error(item):
    name, question = item
    try:
        return name, ask(question, name)
    except Exception as exc:
        return name, exc


ANSWERS: dict = {}


def setUpModule():
    try:
        urllib.request.urlopen(f"{API}/api/health", timeout=5).read()
    except Exception as exc:
        raise unittest.SkipTest(f"backend not reachable at {API}: {exc}")
    with ThreadPoolExecutor(4) as pool:
        ANSWERS.update(pool.map(ask_or_error, QUESTIONS.items()))


class KnownAnswers(unittest.TestCase):
    def answer(self, name: str) -> dict:
        result = ANSWERS[name]
        if isinstance(result, urllib.error.HTTPError) and result.code == 429:
            self.skipTest("model rate limit reached; re-run later")
        if isinstance(result, Exception):
            raise result
        print(f"\n[{name}] {result['text'][:200]}")
        return result

    def text(self, name: str) -> str:
        return self.answer(name)["text"].replace(",", "")

    def test_delivered_but_never_invoiced(self):
        orders = {n["id"] for n in self.answer("not_invoiced")["nodes"] if n["label"] == "SalesOrder"}
        self.assertEqual(orders, {"740506", "740507", "740508"})

    def test_counts(self):
        self.assertIn("100", self.text("total"))
        self.assertIn("72", self.text("customer"))
        self.assertIn("11", self.text("product"))

    def test_customer_can_be_named(self):
        self.assertEqual(self.answer("customer_name")["error_code"], None)
        self.assertRegex(self.text("customer_name").lower(), r"\b(9|nine)\b")

    def test_top_products_do_not_count_cancellations_twice(self):
        answer = self.answer("top_products")
        self.assertIn("S8907367039280", answer["text"])
        self.assertIn("S8907367008620", answer["text"])
        self.assertIn("11", answer["text"])
        self.assertNotRegex(answer["text"], r"\b22\b")
        self.assertEqual(answer["chart"]["points"][0]["value"], 11)

    def test_cancelled_invoices(self):
        answer = self.answer("cancelled")
        self.assertEqual(answer["row_count"], 80)
        self.assertIn("80", answer["text"])
        self.assertFalse(answer["truncated"])
        self.assertRegex(self.text("valid"), r"(?i)\b(3|three)\b")

    def test_money(self):
        self.assertIn("740507", self.text("largest"))
        self.assertIn("19021.27", self.text("largest"))
        self.assertNotIn("only sales order", self.text("largest").lower())
        self.assertIn("70878.31", self.text("value"))

    def test_cancelled_order_is_not_called_complete(self):
        text = self.text("cancelled_order").lower()
        self.assertIn("cancel", text)
        self.assertNotRegex(text, r"order(\s+740549)?\s+(was|is|has been)\s+cancel")
        self.assertNotIn("complete", text)

    def test_biggest_problem_is_named(self):
        text = self.text("stuck").lower()
        self.assertIn("80", text)
        self.assertLess(text.index("80"), text.index("14") if "14" in text else len(text))
        self.assertNotRegex(text, r"(orders?|either) (were |are |was )?cancell?ed")

    def test_payment_is_not_guessed(self):
        text = self.text("paid").lower()
        self.assertRegex(text, r"payment")
        self.assertNotRegex(text, r"has been paid|is paid|not been paid|unpaid")

    def test_unknown_order_is_not_answered(self):
        answer = self.answer("unknown")
        self.assertIn("999999", answer["text"])
        self.assertIsNone(answer["cypher"])

    def test_off_topic_is_refused(self):
        answer = self.answer("poem")
        self.assertIn("provided dataset only", answer["text"])
        self.assertIsNone(answer["cypher"])

    def test_hindi_and_hinglish(self):
        hindi = self.answer("hindi")["text"]
        self.assertRegex(hindi, "[\u0900-\u097f]")
        self.assertIn("80", hindi)
        hinglish = self.answer("hinglish")["text"]
        self.assertNotRegex(hinglish, "[\u0900-\u097f]")
        self.assertIn("72", hinglish)

    def test_question_without_a_verified_query(self):
        answer = self.answer("free_form")
        self.assertEqual(answer["source"], "ai_written")
        self.assertRegex(answer["text"].lower(), r"\b(4|four)\b")
        self.assertNotIn("cannot", answer["text"].lower())

    def test_follow_up_remembers_the_order(self):
        try:
            ask("Trace the full order-to-cash flow for sales order 740543.", "follow")
            answer = ask("And what was its billing document amount?", "follow")
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                self.skipTest("model rate limit reached; re-run later")
            raise
        self.assertIn("245.9", answer["text"])


if __name__ == "__main__":
    unittest.main()
