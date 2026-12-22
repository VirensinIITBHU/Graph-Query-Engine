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

    def test_clean_cypher_strips_fences_and_semicolons(self):
        self.assertEqual(clean_cypher("```cypher\nMATCH (n) RETURN n;\n```"), "MATCH (n) RETURN n")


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

    def test_numbers_that_match_ids_are_included(self):
        self.assertEqual(ids_in_rows([{"x": 320000083}], self.KNOWN), ["320000083"])

    def test_duplicates_are_removed(self):
        rows = [{"a": "740506"}, {"a": "740506"}]
        self.assertEqual(ids_in_rows(rows, self.KNOWN), ["740506"])


if __name__ == "__main__":
    unittest.main()
