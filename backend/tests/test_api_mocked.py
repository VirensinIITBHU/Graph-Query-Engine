"""
Offline API tests: the LLM and the database are replaced with fakes, so these run anywhere.

Run from the backend folder:  python3 -m unittest tests.test_api_mocked -v
"""
import json
import os
import unittest
from unittest import mock

# Dummy settings so the modules import without a real key or database.
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from openai import RateLimitError  # noqa: E402

from app.agents import workflow  # noqa: E402
from app.agents.presentation import message  # noqa: E402
from app.api import chat as chat_api  # noqa: E402
from app.api.graph import journey_events  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def patch_graph(return_value=None, side_effect=None):
    """Replace the compiled agent with one that finishes in a single stage with this state, or raises."""
    stream = mock.MagicMock(side_effect=side_effect) if side_effect else mock.MagicMock(
        side_effect=lambda state: iter([{"summarize": return_value}]))
    return mock.patch("app.api.chat.app_graph", new=mock.MagicMock(stream=stream))


def answer_state(**overrides):
    state = {
        "is_in_domain": True,
        "final_answer": "There are 100 sales orders.",
        "generated_cypher": "MATCH (so:SalesOrder) RETURN count(so) AS n LIMIT 50",
        "db_results": [{"n": 100}],
        "row_count": 1,
        "truncated": False,
        "highlighted_nodes": [],
        "error_message": "",
    }
    state.update(overrides)
    return state


class ChatEndpoint(unittest.TestCase):
    def setUp(self):
        chat_api._sessions.clear()

    def test_answer_is_returned_with_grounded_nodes(self):
        nodes = [{"id": "740506", "label": "SalesOrder"}]
        with patch_graph(return_value=answer_state(
            highlighted_nodes=nodes, db_results=[{"so": "740506"}], row_count=1
        )):
            r = client.post("/api/chat", json={"query": "anything", "session_id": "s1"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["nodes"], [{"id": "740506", "label": "SalesOrder"}])
        self.assertEqual(body["highlighted_nodes"], ["740506"])
        self.assertEqual(body["row_count"], 1)
        self.assertFalse(body["truncated"])
        self.assertIsNone(body["error_code"])

    def test_off_topic_question_is_refused_without_a_query(self):
        with patch_graph(return_value={"is_in_domain": False, "final_answer": message("off_topic", "en")}):
            r = client.post("/api/chat", json={"query": "write a poem", "session_id": "s2"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["text"], message("off_topic", "en"))
        self.assertIsNone(r.json()["cypher"])

    def test_rate_limit_maps_to_429(self):
        request = httpx.Request("POST", "https://example.invalid/v1/chat")
        response = httpx.Response(429, request=request)
        err = RateLimitError("limit", response=response, body=None)
        with patch_graph(side_effect=err):
            r = client.post("/api/chat", json={"query": "q", "session_id": "s3"})
        self.assertEqual(r.status_code, 429)
        self.assertIn("request limit", r.json()["detail"])

    def test_unexpected_error_hides_internal_details(self):
        with patch_graph(side_effect=RuntimeError("secret stack detail")):
            r = client.post("/api/chat", json={"query": "q", "session_id": "s4"})
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("secret", r.text)

    def test_empty_question_is_rejected(self):
        r = client.post("/api/chat", json={"query": "   ", "session_id": "s5"})
        self.assertEqual(r.status_code, 400)

    def test_follow_up_receives_previous_turn_as_history(self):
        with patch_graph(return_value=answer_state(
            final_answer="Customer 320000082 placed order 740543.")) as graph:
            calls = graph.stream
            client.post("/api/chat", json={"query": "Trace order 740543", "session_id": "s6"})
            client.post("/api/chat", json={"query": "and its billing amount?", "session_id": "s6"})
        second_state = calls.call_args_list[1].args[0]
        self.assertIn("Trace order 740543", second_state["history"])
        self.assertIn("Customer 320000082", second_state["history"])

    def test_sessions_do_not_share_history(self):
        with patch_graph(return_value=answer_state()) as graph:
            calls = graph.stream
            client.post("/api/chat", json={"query": "first", "session_id": "a"})
            client.post("/api/chat", json={"query": "second", "session_id": "b"})
        self.assertEqual(calls.call_args_list[1].args[0]["history"], "")

    def test_every_question_starts_from_a_clean_state(self):
        from app.agents.workflow import initial_state
        state = initial_state("q", "")
        self.assertEqual(state["retry_count"], 0)
        self.assertEqual(state["error_message"], "")
        self.assertEqual(state["highlighted_nodes"], [])
        self.assertEqual(state["final_answer"], "")


class FakeSession:
    """Stands in for a Neo4j session: every query returns the same rows."""

    def __init__(self, rows, notifications=()):
        self.rows, self.notifications, self.queries = rows, list(notifications), []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def run(self, query, params=None, **_):
        self.queries.append(getattr(query, "text", query))
        result = mock.MagicMock()
        result.__iter__.return_value = iter([mock.MagicMock(data=lambda r=r: r) for r in self.rows])
        result.consume.return_value.notifications = self.notifications
        return result


class AgentPipeline(unittest.TestCase):
    """The real agent, with scripted model replies and scripted rows."""

    def setUp(self):
        chat_api._sessions.clear()

    def ask(self, replies, rows, notifications=()):
        session = FakeSession(rows, notifications)
        known = ({"740506": "SalesOrder", "740507": "SalesOrder"}, {})
        with mock.patch.object(workflow, "ask", side_effect=replies) as model, \
             mock.patch.object(workflow, "read_session", return_value=session), \
             mock.patch.object(workflow, "known_records", return_value=known):
            r = client.post("/api/chat/stream", json={"query": "q", "session_id": "p"})
        events = [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in r.text.strip().split("\n\n")]
        steps = [d["step"] for e, d in events if e == "step"]
        self.assertEqual(events[-1][0], "answer")
        return steps, events[-1][1], model.call_count, session

    def test_verified_question(self):
        rows = [{"salesOrder": "740506", "status": "not_invoiced"}]
        steps, answer, calls, _ = self.ask(
            ['{"in_domain": true, "language": "en", "query": "order_flow", "params": {"order": "740506"}}',
             "Order 740506 was never invoiced."], rows)
        self.assertEqual(steps, ["understanding", "reading", "answering"])
        self.assertEqual((answer["source"], answer["checked"], calls), ("verified", True, 2))
        self.assertIn("'740506'", answer["cypher"])
        self.assertEqual(answer["highlighted_nodes"], ["740506"])
        self.assertEqual(answer["table"]["rows"], [["740506", "not_invoiced"]])

    def test_unknown_order_is_reported_without_a_query(self):
        steps, answer, calls, session = self.ask(
            ['{"in_domain": true, "language": "en", "query": "order_flow", "params": {"order": "999999"}}'], [])
        self.assertIn("999999", answer["text"])
        self.assertEqual((steps, calls, session.queries, answer["cypher"]), (["understanding"], 1, [], None))

    def test_written_query_and_bad_query_retry(self):
        free = '{"in_domain": true, "language": "en", "query": null}'
        steps, answer, _, _ = self.ask(
            [free, "MATCH (n) DELETE n", "MATCH (n:SalesOrder) RETURN count(n) AS n", "There are 100."], [{"n": 100}])
        self.assertEqual(steps, ["understanding", "writing", "reading", "writing", "reading", "answering"])
        self.assertEqual((answer["source"], answer["text"]), ("ai_written", "There are 100."))

    def test_unknown_property_never_becomes_an_answer(self):
        note = {"code": "Neo.ClientNotification.Statement.UnknownPropertyKeyWarning", "description": "amount"}
        q = "MATCH (n:SalesOrder) RETURN n.amount AS a"
        _, answer, _, _ = self.ask(['{"in_domain": true, "query": null}', q, q, q], [{"a": None}], [note])
        self.assertEqual((answer["text"], answer["error_code"]), (message("failed", "en"), "internal"))

    def test_invented_number_is_rewritten_then_replaced(self):
        route = '{"in_domain": true, "language": "en", "query": "order_flow", "params": {"order": "740506"}}'
        rows = [{"salesOrder": "740506"}]
        _, answer, _, _ = self.ask([route, "Order 740599.", "Order 740506."], rows)
        self.assertEqual(answer["text"], "Order 740506.")
        _, answer, _, _ = self.ask([route, "Order 740599.", "Order 740598."], rows)
        self.assertEqual(answer["text"], message("rows_only", "en", count=1))

    def test_backwards_link_is_turned_round_without_another_attempt(self):
        free = '{"in_domain": true, "language": "en", "query": null}'
        _, answer, calls, session = self.ask(
            [free, "MATCH (p:Plant)-[:SHIPS_FROM]->(d:Delivery) RETURN count(d) AS n", "There are 100."], [{"n": 100}])
        self.assertEqual((answer["text"], calls, len(session.queries)), ("There are 100.", 3, 1))
        self.assertIn("(p:Plant)<-[:SHIPS_FROM]-(d:Delivery)", session.queries[0])
        self.assertIn("(p:Plant)<-[:SHIPS_FROM]-(d:Delivery)", answer["cypher"])

    def test_every_earlier_problem_is_shown_on_retry(self):
        free = '{"in_domain": true, "language": "en", "query": null}'
        backwards = "MATCH (c:Customer)-[:PLACED]->(d:Delivery) RETURN count(d) AS n"
        delete = "MATCH (n) DELETE n"
        prompts = []

        def model(prompt):
            prompts.append(prompt)
            return [free, backwards, delete, "MATCH (n:SalesOrder) RETURN count(n) AS n", "There are 100."][len(prompts) - 1]

        session = FakeSession([{"n": 100}])
        with mock.patch.object(workflow, "ask", side_effect=model), \
             mock.patch.object(workflow, "read_session", return_value=session), \
             mock.patch.object(workflow, "known_records", return_value=({}, {})):
            client.post("/api/chat", json={"query": "q", "session_id": "p2"})
        self.assertIn("1. (Customer)-[:PLACED]->(Delivery) joins the wrong labels", prompts[3])
        self.assertIn("2. The query uses DELETE", prompts[3])

    def test_written_query_with_no_rows_is_checked_once(self):
        free = '{"in_domain": true, "language": "en", "query": null}'
        q = "MATCH (n:SalesOrder) WHERE n.flowStatus = 'x' RETURN n.id AS id"
        steps, answer, calls, session = self.ask([free, q, q], [])
        self.assertEqual(steps, ["understanding", "writing", "reading", "writing", "reading", "answering"])
        self.assertEqual((answer["text"], answer["error_code"], calls, len(session.queries)),
                         (message("no_rows", "en"), None, 3, 2))

    def test_no_rows_gives_a_fixed_reply(self):
        _, answer, calls, _ = self.ask(
            ['{"in_domain": true, "language": "hinglish", "query": "split_deliveries"}'], [])
        self.assertEqual((answer["text"], calls), (message("no_rows", "hinglish"), 1))

    def test_stream_reports_rate_limit(self):
        err = RateLimitError("x", response=httpx.Response(429, request=httpx.Request("POST", "http://x")), body=None)
        with patch_graph(side_effect=err):
            r = client.post("/api/chat/stream", json={"query": "q", "session_id": "r"})
        self.assertIn("event: error", r.text)
        self.assertIn('"status": 429', r.text)


class Journey(unittest.TestCase):
    def test_events_are_dated_and_ordered(self):
        events = journey_events({
            "order": "1", "amount": 10.0, "created": "2025-04-02T00:00", 
            "deliveries": [{"id": "d", "created": "2025-04-02T00:00", "goodsIssued": None}],
            "billing": [
                {"id": "x", "kind": "cancellation", "created": "2025-07-24T00:00", "amount": 10.0, "journal": "jx"},
                {"id": "i", "kind": "invoice", "created": "2025-04-03T00:00", "amount": 10.0, "journal": "j"},
            ],
        })
        self.assertEqual([e["kind"] for e in events],
                         ["ordered", "delivery_created", "invoiced", "posted", "invoice_cancelled"])
        self.assertEqual(events[-1]["date"], "2025-07-24")


class HealthEndpoint(unittest.TestCase):
    def test_health_ok_when_database_answers(self):
        session = mock.MagicMock()
        with mock.patch("app.main.read_session") as rs:
            rs.return_value.__enter__.return_value = session
            r = client.get("/api/health")
        self.assertEqual(r.status_code, 200)

    def test_health_503_when_database_is_down(self):
        with mock.patch("app.main.read_session", side_effect=RuntimeError("down")):
            r = client.get("/api/health")
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
