"""
Offline unit tests for the query guards. No LLM, database or API key needed.

Run from the backend folder:  python3 -m unittest tests.test_guards -v
"""
import unittest

from app.agents.guards import (
    RELATIONSHIPS,
    check_read_only,
    clean_cypher,
    fix_directions,
    impossible_filters,
    effective_limit,
    ensure_limit,
    ids_in_rows,
    tidy_numbers,
    unknown_names,
    wrong_directions,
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

    def test_keywords_inside_quoted_text_are_allowed(self):
        for q in [
            "MATCH (p:Product) WHERE toLower(p.name) CONTAINS 'gift set' RETURN p.id",
            'MATCH (p:Product) WHERE p.name = "Drop Earrings" RETURN p.id',
            r"MATCH (c:Customer) WHERE c.name = 'Merge \'n\' Call' RETURN c.id",
        ]:
            self.assertIsNone(check_read_only(q), q)

    def test_quotes_cannot_hide_a_write(self):
        for q in [
            "MATCH (n) WHERE n.name = 'x' DELETE n",
            "MATCH (n) /* ' */ DELETE n /* ' */",
            "MATCH (n) // '\nDELETE n // '",
            r"MATCH (n) WHERE n.name = 'a\\' DELETE n //'",
            "MATCH (n) WHERE n.name = 'never closed DELETE n",
            r"MATCH (n) WHERE n.name = 'a\u0027 DELETE n //'",
        ]:
            self.assertIsNotNone(check_read_only(q), q)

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

    def test_limit_in_a_comment_does_not_count(self):
        self.assertEqual(ensure_limit(clean_cypher("MATCH (n) RETURN n // LIMIT 5000")), "MATCH (n) RETURN n\nLIMIT 50")

    def test_comment_after_the_limit_does_not_hide_it(self):
        q = "MATCH (n) RETURN n LIMIT 5 // top five"
        self.assertEqual(ensure_limit(clean_cypher(q)), "MATCH (n) RETURN n LIMIT 5")

    def test_slashes_in_quoted_text_are_not_comments(self):
        q = "MATCH (n) WHERE n.name = 'http://x' RETURN n"
        self.assertEqual(clean_cypher(q), q)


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


class DirectionCheck(unittest.TestCase):
    # The query the model really wrote for "cancelled invoices per plant": it ran, found nothing, raised nothing.
    BACKWARDS = """MATCH (p:Plant)-[:SHIPS_FROM]->(d:Delivery)
MATCH (d)-[:BILLED_FOR]->(inv:BillingDocument)
MATCH (canc:BillingDocument)-[:CANCELS]->(inv)
RETURN p.id, count(DISTINCT inv) AS n"""

    def test_backwards_links_are_named(self):
        problem = wrong_directions(self.BACKWARDS)
        self.assertIn("(Plant)-[:SHIPS_FROM]->(Delivery) is backwards", problem)
        self.assertIn("(Delivery)-[:BILLED_FOR]->(BillingDocument) is backwards", problem)
        self.assertNotIn("CANCELS", problem)

    def test_correct_queries_pass_in_either_writing_direction(self):
        for q in [
            "MATCH (c:BillingDocument)-[:CANCELS]->(i:BillingDocument)-[:BILLED_FOR]->(d:Delivery)-[:SHIPS_FROM]->(p:Plant) RETURN p.id",
            "MATCH (pl:Plant)<-[:SHIPS_FROM]-(d:Delivery)<-[:BILLED_FOR]-(i:BillingDocument {kind:'invoice'}) RETURN pl.id",
            "MATCH (c:Customer) WHERE NOT (c)-[:PLACED]->(:SalesOrder) RETURN c.id",
            "MATCH (so:SalesOrder)-[r:CONTAINS {quantity: 1}]->(p:Product) RETURN so.id",
        ]:
            self.assertIsNone(wrong_directions(q), q)

    def test_wrong_labels_and_left_arrows_are_caught(self):
        self.assertIn("is backwards", wrong_directions("MATCH (so:SalesOrder)<-[:CONTAINS]-(p:Product) RETURN so.id"))
        self.assertIn("wrong labels", wrong_directions("MATCH (c:Customer)-[:PLACED]->(d:Delivery) RETURN c.id"))

    def test_unlabelled_or_undirected_hops_are_left_alone(self):
        self.assertIsNone(wrong_directions("MATCH (a)-[:PLACED]->(b) RETURN a"))
        self.assertIsNone(wrong_directions("MATCH (p:Plant)-[:SHIPS_FROM]-(d:Delivery) RETURN p"))

    def test_no_verified_query_is_flagged(self):
        from app.agents.verified_queries import QUERIES
        for name, q in QUERIES.items():
            self.assertIsNone(wrong_directions(q.cypher), name)

    def test_backwards_links_are_turned_round(self):
        fixed = fix_directions(self.BACKWARDS)
        self.assertIn("(p:Plant)<-[:SHIPS_FROM]-(d:Delivery)", fixed)
        self.assertIn("(d)<-[:BILLED_FOR]-(inv:BillingDocument)", fixed)
        self.assertIn("(canc:BillingDocument)-[:CANCELS]->(inv)", fixed)
        self.assertIsNone(wrong_directions(fixed))
        chain = "MATCH (so:SalesOrder)<-[r:CONTAINS {quantity: 1}]-(p:Product)<-[:BILLS_PRODUCT]-(b:BillingDocument) RETURN so.id"
        self.assertEqual(fix_directions(chain),
                         "MATCH (so:SalesOrder)-[r:CONTAINS {quantity: 1}]->(p:Product)<-[:BILLS_PRODUCT]-(b:BillingDocument) RETURN so.id")

    def test_correct_and_wrong_label_queries_are_not_rewritten(self):
        from app.agents.verified_queries import QUERIES
        for q in [q.cypher for q in QUERIES.values()] + ["MATCH (c:Customer)-[:PLACED]->(d:Delivery) RETURN c.id"]:
            self.assertEqual(fix_directions(q), q)

    def test_schema_shown_to_the_model_matches(self):
        from app.agents.workflow import SCHEMA
        for rel, (start, end) in RELATIONSHIPS.items():
            self.assertRegex(SCHEMA, rf"\({start}[^)]*\)-\[:{rel}[^\]]*\]->\({end}[^)]*\)", rel)


class ImpossibleFilters(unittest.TestCase):
    def test_valid_invoice_that_was_cancelled_is_caught(self):
        # The filter the model kept writing for "invoices that were later cancelled".
        for q in [
            "MATCH (inv:BillingDocument {kind:'invoice', status:'valid'})-[:BILLED_FOR]->(d:Delivery) "
            "MATCH (canc:BillingDocument)-[:CANCELS]->(inv) RETURN count(inv)",
            "MATCH (inv:BillingDocument)<-[:CANCELS]-(c:BillingDocument) WHERE inv.status = 'valid' RETURN count(inv)",
        ]:
            self.assertIn("can never match", impossible_filters(q), q)

    def test_status_on_a_cancellation_is_caught(self):
        # Also written by the model: cancellations have no status, so this found nothing.
        for q in [
            "MATCH (c:BillingDocument {kind:'cancellation', status:'cancelled'})-[:CANCELS]->(i:BillingDocument) RETURN count(c)",
            "MATCH (i:BillingDocument)<-[:CANCELS]-(c:BillingDocument) WHERE c.status = 'cancelled' RETURN count(c)",
            "MATCH (c:BillingDocument) WHERE c.kind = 'cancellation' AND c.status = 'valid' RETURN count(c)",
        ]:
            self.assertIn("cancellations have no status", impossible_filters(q), q)

    def test_optional_or_negated_cancels_is_fine(self):
        for q in [
            "MATCH (i:BillingDocument {status:'valid'}) WHERE NOT (i)<-[:CANCELS]-() RETURN i.id",
            "MATCH (i:BillingDocument {status:'valid'}) OPTIONAL MATCH (x:BillingDocument)-[:CANCELS]->(i) RETURN i.id",
            "MATCH (i:BillingDocument)<-[:CANCELS]-(c:BillingDocument) WHERE i.status = 'cancelled' RETURN i.id",
        ]:
            self.assertIsNone(impossible_filters(q), q)

    def test_no_verified_query_is_flagged(self):
        from app.agents.verified_queries import QUERIES
        for name, q in QUERIES.items():
            self.assertIsNone(impossible_filters(q.cypher), name)


class CleanCypher(unittest.TestCase):
    def test_a_lead_in_line_is_dropped(self):
        self.assertEqual(clean_cypher("Here is the query:\nMATCH (n) RETURN n;"), "MATCH (n) RETURN n")


if __name__ == "__main__":
    unittest.main()
