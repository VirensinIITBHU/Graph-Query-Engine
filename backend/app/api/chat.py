import json
import logging
import threading
import time
from collections import deque
from typing import Any, Iterator, Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from openai import RateLimitError
from pydantic import BaseModel

from app.agents.presentation import chart_from_rows, table_from_rows
from app.agents.verified_queries import QUERIES
from app.agents.workflow import app_graph, initial_state

log = logging.getLogger("chat")
router = APIRouter()

HISTORY_TURNS = 4      # previous question/answer pairs kept per session
MAX_SESSIONS = 500     # oldest sessions are dropped beyond this
_sessions: dict[str, deque] = {}
_sessions_lock = threading.Lock()

ErrorCode = Literal["rate_limit", "internal", "bad_request"] | None
Step = Literal["understanding", "writing", "reading", "answering"]


class ChatRequest(BaseModel):
    query: str
    context: str | None = None
    session_id: str = "default_session"


class NodeRef(BaseModel):
    id: str
    label: str


class ChartPoint(BaseModel):
    label: str
    value: float


class Chart(BaseModel):
    x: str
    y: str
    points: list[ChartPoint]


class Table(BaseModel):
    columns: list[str]
    rows: list[list[Any]]


class ChatResponse(BaseModel):
    role: str = "agent"
    text: str
    cypher: str | None = None
    source: Literal["verified", "ai_written"] | None = None  # who wrote the query
    checked: bool = False              # every ID and number in the text was found in the rows
    latency: str
    nodes: list[NodeRef] = []          # nodes returned by the query, for highlighting
    highlighted_nodes: list[str] = []  # the same IDs, kept for older clients
    row_count: int | None = None
    truncated: bool = False
    table: Table | None = None         # the rows themselves
    chart: Chart | None = None         # drawn from the rows, never from the model's text
    error_code: ErrorCode = None


def get_history(session_id: str) -> str:
    with _sessions_lock:
        turns = list(_sessions.get(session_id, []))
    return "\n".join(f"User: {q}\nAssistant: {a}" for q, a in turns)


def remember(session_id: str, question: str, answer: str) -> None:
    with _sessions_lock:
        if session_id not in _sessions and len(_sessions) >= MAX_SESSIONS:
            _sessions.pop(next(iter(_sessions)))
        turns = _sessions.setdefault(session_id, deque(maxlen=HISTORY_TURNS))
        turns.append((question, answer[:600]))


def next_step(finished: str, state: dict) -> Step:
    """What the agent does after a stage finishes, for the live progress display."""
    if finished == "route":
        return "reading" if state.get("query_name") else "writing"
    if finished == "generate":
        return "reading"
    return "writing" if state.get("error_message") else "answering"


def build_response(state: dict, latency: str) -> ChatResponse:
    text = state.get("final_answer") or "Sorry, I couldn't generate an answer."
    cypher = state.get("generated_cypher") or None
    if not cypher:  # refused, or the record does not exist: nothing was queried
        return ChatResponse(text=text, latency=latency)

    name, rows = state.get("query_name"), state.get("db_results") or []
    nodes = state.get("highlighted_nodes") or []
    return ChatResponse(
        text=text,
        cypher=cypher,
        source="verified" if name else "ai_written",
        checked=bool(state.get("checked")),
        latency=latency,
        nodes=[NodeRef(**n) for n in nodes],
        highlighted_nodes=[n["id"] for n in nodes],
        row_count=state.get("row_count"),
        truncated=bool(state.get("truncated")),
        table=table_from_rows(rows),
        chart=(chart_from_rows(rows, QUERIES[name].chart) if QUERIES[name].chart else None)
        if name else chart_from_rows(rows),
        error_code="internal" if state.get("error_message") else None,
    )


def answer_question(request: ChatRequest) -> Iterator[Step | ChatResponse]:
    """Runs the agent. Yields each step as it starts, then the finished answer."""
    start = time.time()
    question = request.query.strip()
    model_question = question
    if request.context:
        model_question = f"System Context: {request.context}\nUser Question: {question}"

    state = initial_state(model_question, get_history(request.session_id))
    try:
        yield "understanding"
        for update in app_graph.stream(state):
            for node, changes in update.items():
                if not isinstance(changes, dict) or node == "__end__":
                    continue
                state.update(changes)
                if not state.get("final_answer"):
                    yield next_step(node, state)
    except RateLimitError:
        log.warning("model rate limit reached (session=%s)", request.session_id)
        raise HTTPException(
            status_code=429,
            detail="The language model's request limit has been reached. Please try again later.",
        )
    except Exception:
        log.exception("chat pipeline failed (session=%s)", request.session_id)
        raise HTTPException(status_code=500, detail="Something went wrong while answering. Please try again.")

    response = build_response(state, f"{round((time.time() - start) * 1000)}ms")
    remember(request.session_id, question, response.text)
    log.info(
        "answered in %s query=%s rows=%s truncated=%s highlights=%d cypher=%s",
        response.latency, state.get("query_name") or response.source or "none", response.row_count,
        response.truncated, len(response.nodes), " ".join((response.cypher or "").split())[:300],
    )
    yield response


def require_question(request: ChatRequest) -> None:
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Question is empty.")


# Plain `def` handlers: the agent blocks while it waits for the model, so FastAPI runs these in threads.
@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    require_question(request)
    *_, answer = answer_question(request)
    return answer


@router.post("/chat/stream")
def chat_stream(request: ChatRequest):
    """The same answer as /chat, sent as server-sent events: `step` events, then `answer` or `error`."""
    require_question(request)

    def events() -> Iterator[str]:
        def event(name: str, data: Any) -> str:
            return f"event: {name}\ndata: {json.dumps(data)}\n\n"

        try:
            for item in answer_question(request):
                if isinstance(item, ChatResponse):
                    yield event("answer", item.model_dump())
                else:
                    yield event("step", {"step": item})
        except HTTPException as exc:
            yield event("error", {"status": exc.status_code, "detail": exc.detail})

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
