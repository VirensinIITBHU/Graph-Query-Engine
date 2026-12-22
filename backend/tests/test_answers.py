"""
Offline tests for routing, verified queries, the answer check and charts. No LLM or database needed.
"""
import unittest

from app.agents.guards import check_read_only, effective_limit, wrong_totals
from app.agents.presentation import (
    MESSAGES, chart_from_rows, column_totals, digits_for_words, message, states, table_from_rows, unsupported_values,
)
from app.agents.verified_queries import (
    QUERIES, UnknownRecord, describe_all, describe_result, key_figure, parse_route, readable, resolve_params,
)

LABELS = {"740506": "SalesOrder", "320000083": "Customer", "310000108": "Customer", "80737721": "Delivery"}
NAMES = {"320000083": "Nelson, Fitzpatrick and Jordan", "310000108": "Cardenas, Parker and Avila"}


def example_params(name):
    samples = {"SalesOrder": "740506", "Customer": "320000083", "Product": "S1", "count": 5}
    return {k: kind[0] if isinstance(kind, list) else samples[kind] for k, kind in QUERIES[name].params.items()}


class VerifiedQueries(unittest.TestCase):
    def test_every_query_is_safe_complete_and_limited(self):
        for name, q in QUERIES.items():
            with self.subTest(name):
                params = example_params(name)
                shown = readable(q.cypher, params)
                self.assertIsNone(check_read_only(shown))
                self.assertIsNone(wrong_totals(shown))
                self.assertNotIn("$", shown)
                self.assertLessEqual(effective_limit(shown), 200)
                self.assertNotIn("{", describe_result(name, params, 3))
                self.assertIn(name, describe_all())
                if q.chart:
                    self.assertTrue(all(f"AS {c}" in q.cypher or f"{c}," in q.cypher for c in q.chart))


class Routing(unittest.TestCase):
    def test_reads_json_with_surrounding_text(self):
        r = parse_route('Sure: {"in_domain": true, "language": "en", "query": "order_flow", "params": {"order": "1"}} ok', "q")
        self.assertEqual((r.query, r.params), ("order_flow", {"order": "1"}))

    def test_unusable_replies_are_rejected(self):
        for reply in ["", "YES", "{broken", '{"language": "en"}', '{"in_domain": "yes"}']:
            self.assertIsNone(parse_route(reply, "q"), reply)

    def test_invented_query_name_is_ignored(self):
        self.assertIsNone(parse_route('{"in_domain": true, "query": "drop_everything"}', "q").query)

    def test_devanagari_wins_over_the_models_language_guess(self):
        self.assertEqual(parse_route('{"in_domain": true, "language": "en"}', "कितने ऑर्डर हैं?").language, "hi")
        self.assertEqual(parse_route('{"in_domain": true, "language": "hinglish"}', "kitne order").language, "hinglish")

    def test_real_id_and_unique_name_are_accepted(self):
        self.assertEqual(resolve_params("order_flow", {"order": "740506"}, LABELS, NAMES), {"order": "740506"})
        self.assertEqual(resolve_params("customer_orders", {"customer": "nelson"}, LABELS, NAMES), {"customer": "320000083"})

    def test_missing_record_is_reported(self):
        with self.assertRaises(UnknownRecord):
            resolve_params("order_flow", {"order": "999999"}, LABELS, NAMES)

    def test_wrong_type_ambiguous_name_and_bad_status_fall_back(self):
        self.assertIsNone(resolve_params("order_flow", {"order": "80737721"}, LABELS, NAMES))
        self.assertIsNone(resolve_params("customer_orders", {"customer": "an"}, LABELS, NAMES))
        self.assertIsNone(resolve_params("orders_by_status", {"status": "lost"}, LABELS, NAMES))

    def test_counts_are_kept_in_range(self):
        for given, expected in [(5, 5), ("3", 3), (9999, 50), (-1, 1), (None, 10)]:
            self.assertEqual(resolve_params("largest_orders", {"limit": given}, LABELS, NAMES), {"limit": expected})


class AnswerCheck(unittest.TestCase):
    ROWS = [{"salesOrder": "740506", "amount": 17108.25, "date": "2025-04-02", "product": "SERUM 30ML"}]

    def test_supported_values_pass(self):
        for text in ["Order 740506 is worth 17,108.25 INR.", "₹17108.3 on 2 April 2025", "1. SERUM 30ML", "ऑर्डर ७४०५०६"]:
            self.assertEqual(unsupported_values(text, self.ROWS), [], text)

    def test_invented_id_and_number_are_caught(self):
        self.assertEqual(unsupported_values("Order 740599 is worth 17109", self.ROWS), ["17109", "740599"])
        self.assertEqual(unsupported_values("कुल ९९ ऑर्डर", self.ROWS), ["99"])

    def test_number_words_are_checked_too(self):
        self.assertEqual(unsupported_values("Eighty orders", self.ROWS, 80), [])
        self.assertEqual(unsupported_values("Seventy orders", self.ROWS, 80), ["70"])
        self.assertEqual(digits_for_words("Eighty-three orders, fourteen late, two early"), "83 orders, 14 late, two early")

    def test_key_figure_of_lists_and_rankings(self):
        self.assertEqual(key_figure("orders_by_status", [{}] * 80), 80)
        self.assertIsNone(key_figure("orders_by_status", [{}] * 3))
        self.assertEqual(key_figure("top_products_by_invoices", [{"invoices": 11}, {"invoices": 8}]), 11)
        self.assertIsNone(key_figure("record_counts", [{"total": 123}]))
        self.assertTrue(states("worth 27,776.93 INR", 27776.93))
        self.assertFalse(states("The following orders: 740580", 80))

    def test_indian_digit_grouping(self):
        self.assertEqual(unsupported_values("₹1,23,456.5", [{"a": 123456.5}]), [])

    def test_question_and_row_count_count_as_known(self):
        self.assertEqual(unsupported_values("72 orders above 1000", self.ROWS, "above 1000?", 72), [])


class Presentation(unittest.TestCase):
    def test_chart_uses_the_rows_exactly(self):
        chart = chart_from_rows([{"city": "A", "orders": 2}, {"city": "B", "orders": 1}])
        self.assertEqual(chart, {"x": "city", "y": "orders", "points": [{"label": "A", "value": 2}, {"label": "B", "value": 1}]})

    def test_no_chart_when_rows_do_not_fit(self):
        self.assertIsNone(chart_from_rows([]))
        self.assertIsNone(chart_from_rows([{"a": "x", "b": 1}]))
        self.assertIsNone(chart_from_rows([{"a": "x", "b": 1, "c": 2}] * 3))
        self.assertIsNone(chart_from_rows([{"a": "x", "b": "y"}] * 3))
        self.assertIsNone(chart_from_rows([{"a": "x", "b": None}] * 3))

    def test_totals_and_table(self):
        rows = [{"id": "a", "amount": 1.1}, {"id": "b", "amount": 2.2}]
        self.assertEqual(column_totals(rows), {"amount": 3.3})
        self.assertEqual(table_from_rows(rows), {"columns": ["id", "amount"], "rows": [["a", 1.1], ["b", 2.2]]})
        self.assertIsNone(table_from_rows([{"n": {"id": "a"}}]))

    def test_every_message_exists_in_every_language(self):
        for key, texts in MESSAGES.items():
            self.assertEqual(set(texts), {"en", "hi", "hinglish"}, key)
        self.assertIn("999", message("unknown_record", "hi", value="999"))


if __name__ == "__main__":
    unittest.main()
