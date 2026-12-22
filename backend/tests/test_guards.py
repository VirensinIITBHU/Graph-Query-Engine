"""
Offline unit tests for the query guards. No LLM, database or API key needed.

Run from the backend folder:  python3 -m unittest tests.test_guards -v
"""
import unittest

from app.agents.guards import (
    check_read_only,
    clean_cypher,
    effective_limit,
    ensure_limit,
    ids_in_rows,
    tidy_numbers,
    unknown_names,
    wrong_totals,
)


class ReadOnlyCheck(unittest.TestCase):
    def test_plain_read_is_allowed(self):
        self.assertIsNone(check_read_only("MATCH (n:SalesOrder) RETURN n.id LIMIT 5"))

    def test_write_keywords_are_blocked(self):
        for q in [
            "MATCH (n) DELETE n",
            "MATCH (n) DETACH DELETE n",
            "CREATE (n:Foo) RETURN n",
            "MERGE (n:Foo) RETURN n",
            "MATCH (n) SET n.x = 1 RETURN n",
            "CALL apoc.cypher.runWrite('x', {}) YIELD value RETURN value",
            "LOAD CSV FROM 'http://x' AS row RETURN row",
        ]:
            self.assertIsNotNone(check_read_only(q), q)

    def test_identifiers_containing_keywords_are_allowed(self):
        # Substring matching used to block these; whole-word matching must not.
        self.assertIsNone(check_read_only("MATCH (so:SalesOrder) RETURN so.settled, so.offset LIMIT 5"))
        self.assertIsNone(check_read_only("MATCH (n) WHERE n.createdBy = 'x' RETURN n LIMIT 5"))

    def test_must_start_with_a_read_clause(self):
        self.assertIsNotNone(check_read_only("DROP INDEX foo"))
        self.assertIsNotNone(check_read_only(""))


class LimitHandling(unittest.TestCase):
    def test_limit_is_appended_when_missing(self):
        self.assertEqual(ensure_limit("MATCH (n) RETURN n"), "MATCH (n) RETURN n\nLIMIT 50")

    def test_existing_limit_is_kept(self):
        q = "MATCH (n) RETURN n LIMIT 7"
        self.assertEqual(ensure_limit(q), q)
        self.assertEqual(effective_limit(q), 7)

    def test_effective_limit_defaults_to_50(self):
        self.assertEqual(effective_limit("MATCH (n) RETURN n\nLIMIT 50"), 50)

    def test_limit_inside_the_query_does_not_count(self):
        q = "MATCH (n) WITH n LIMIT 3 MATCH (n)--(m) RETURN m"
        self.assertTrue(ensure_limit(q).endswith("LIMIT 50"))

    def test_huge_limit_is_capped(self):
        self.assertEqual(ensure_limit("MATCH (n) RETURN n LIMIT 99999"), "MATCH (n) RETURN n LIMIT 200")

    def test_clean_cypher_strips_fences_and_semicolons(self):
        self.assertEqual(clean_cypher("```cypher\nMATCH (n) RETURN n;\n```"), "MATCH (n) RETURN n")


class SilentMistakes(unittest.TestCase):
    """Queries that run fine but would give a wrong or empty answer."""

    def test_unknown_names_become_an_error(self):
        note = {"code": "Neo.ClientNotification.Statement.UnknownPropertyKeyWarning", "description": "no property `amount`"}
        self.assertIn("amount", unknown_names([note]))
        self.assertIsNone(unknown_names([{"code": "Neo.ClientNotification.Statement.CartesianProduct"}]))
        self.assertIsNone(unknown_names(None))

    def test_distinct_sums_are_refused(self):
        self.assertIsNotNone(wrong_totals("MATCH (o) RETURN sum(DISTINCT o.totalNetAmount)"))
        self.assertIsNone(wrong_totals("MATCH (o) WITH DISTINCT o RETURN sum(o.totalNetAmount), count(DISTINCT o)"))

    def test_float_noise_is_removed(self):
        self.assertEqual(tidy_numbers([{"a": 749.9000000000001, "b": "x", "c": 3}]), [{"a": 749.9, "b": "x", "c": 3}])


class GroundedHighlights(unittest.TestCase):
    KNOWN = {"740506", "740507", "320000083", "80737721"}

    def test_only_ids_in_rows_are_returned(self):
        rows = [{"salesOrder": "740506", "delivery": "80737721"}]
        self.assertEqual(ids_in_rows(rows, self.KNOWN), ["740506", "80737721"])

    def test_ids_mentioned_only_in_text_are_not_returned(self):
        # The old regex approach would have picked up IDs from the answer text.
        rows = [{"count": 3}]
        self.assertEqual(ids_in_rows(rows, self.KNOWN), [])

    def test_nested_node_properties_are_searched(self):
        rows = [{"so": {"id": "740507", "soldToParty": "320000083"}}]
        self.assertEqual(ids_in_rows(rows, self.KNOWN), ["740507", "320000083"])

    def test_numbers_are_not_mistaken_for_ids(self):
        # IDs are text in the graph; plant "1920" must not light up because a total is 1920.
        self.assertEqual(ids_in_rows([{"total": 1920}], self.KNOWN | {"1920"}), [])

    def test_duplicates_are_removed(self):
        rows = [{"a": "740506"}, {"a": "740506"}]
        self.assertEqual(ids_in_rows(rows, self.KNOWN), ["740506"])


if __name__ == "__main__":
    unittest.main()
