"""
Offline API tests: the LLM and the database are replaced with fakes, so these run anywhere.

Run from the backend folder:  python3 -m unittest tests.test_api_mocked -v
"""
import os
import unittest
from unittest import mock

# Dummy settings so the modules import without a real key or database.
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("NEO4J_URI", "bolt://localhost:7687")

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from openai import RateLimitError  # noqa: E402

from app.agents.guards import OUT_OF_DOMAIN  # noqa: E402
from app.api import chat as chat_api  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def patch_graph(**kwargs):
    """Replace the compiled agent with a mock whose invoke() returns/raises as configured."""
    return mock.patch("app.api.chat.app_graph", new=mock.MagicMock(invoke=mock.MagicMock(**kwargs)))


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
        with patch_graph(return_value={"is_in_domain": False}):
            r = client.post("/api/chat", json={"query": "write a poem", "session_id": "s2"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["text"], OUT_OF_DOMAIN)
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
            invoke = graph.invoke
            client.post("/api/chat", json={"query": "Trace order 740543", "session_id": "s6"})
            client.post("/api/chat", json={"query": "and its billing amount?", "session_id": "s6"})
        second_state = invoke.call_args_list[1].args[0]
        self.assertIn("Trace order 740543", second_state["history"])
        self.assertIn("Customer 320000082", second_state["history"])

    def test_sessions_do_not_share_history(self):
        with patch_graph(return_value=answer_state()) as graph:
            invoke = graph.invoke
            client.post("/api/chat", json={"query": "first", "session_id": "a"})
            client.post("/api/chat", json={"query": "second", "session_id": "b"})
        self.assertEqual(invoke.call_args_list[1].args[0]["history"], "")

    def test_every_question_starts_from_a_clean_state(self):
        from app.agents.workflow import initial_state
        state = initial_state("q", "")
        self.assertEqual(state["retry_count"], 0)
        self.assertEqual(state["error_message"], "")
        self.assertEqual(state["highlighted_nodes"], [])
        self.assertEqual(state["final_answer"], "")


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
