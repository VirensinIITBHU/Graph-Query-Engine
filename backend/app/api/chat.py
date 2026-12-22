import logging
import threading
import time
from collections import deque
from typing import Literal

from fastapi import APIRouter, HTTPException
from openai import RateLimitError
from pydantic import BaseModel

from app.agents.guards import OUT_OF_DOMAIN
from app.agents.workflow import app_graph, initial_state

log = logging.getLogger("chat")
router = APIRouter()

HISTORY_TURNS = 4      # previous question/answer pairs kept per session
MAX_SESSIONS = 500     # oldest sessions are dropped beyond this
_sessions: dict[str, deque] = {}
_sessions_lock = threading.Lock()

ErrorCode = Literal["rate_limit", "internal", "bad_request"] | None


class ChatRequest(BaseModel):
    query: str
    context: str | None = None
    session_id: str = "default_session"


class NodeRef(BaseModel):
    id: str
    label: str


class ChatResponse(BaseModel):
    role: str
    text: str
    cypher: str | None = None
    latency: str
    nodes: list[NodeRef] = []          # nodes returned by the query, for highlighting
    highlighted_nodes: list[str] = []  # the same IDs, kept for older clients
    row_count: int | None = None
    truncated: bool = False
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


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    start = time.time()
    question = request.query.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is empty.")

    model_question = question
    if request.context:
        model_question = f"System Context: {request.context}\nUser Question: {question}"

    history = get_history(request.session_id)
    config = {"configurable": {"thread_id": request.session_id}}

    try:
        result = app_graph.invoke(initial_state(model_question, history), config=config)
    except RateLimitError:
        log.warning("model rate limit reached (session=%s)", request.session_id)
        raise HTTPException(
            status_code=429,
            detail="The language model's request limit has been reached. Please try again later.",
        )
    except Exception:
        log.exception("chat pipeline failed (session=%s)", request.session_id)
        raise HTTPException(status_code=500, detail="Something went wrong while answering. Please try again.")

    latency_ms = round((time.time() - start) * 1000)
    latency = f"{latency_ms}ms"

    if not result.get("is_in_domain", False):
        remember(request.session_id, question, OUT_OF_DOMAIN)
        log.info("off-topic question refused (%s)", latency)
        return ChatResponse(role="agent", text=OUT_OF_DOMAIN, latency=latency)

    answer = result.get("final_answer") or "Sorry, I couldn't generate an answer."
    remember(request.session_id, question, answer)

    nodes = result.get("highlighted_nodes") or []
    cypher = result.get("generated_cypher") or None
    log.info(
        "answered in %s rows=%s truncated=%s highlights=%d cypher=%s",
        latency, result.get("row_count"), result.get("truncated"), len(nodes),
        (cypher or "").replace("\n", " ")[:300],
    )

    error_code: ErrorCode = None
    if result.get("error_message") and not result.get("db_results"):
        error_code = "internal"

    return ChatResponse(
        role="agent",
        text=answer,
        cypher=cypher,
        latency=latency,
        nodes=[NodeRef(**n) for n in nodes],
        highlighted_nodes=[n["id"] for n in nodes],
        row_count=result.get("row_count"),
        truncated=bool(result.get("truncated")),
        error_code=error_code,
    )
