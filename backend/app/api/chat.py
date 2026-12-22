import logging
import threading
import time
from collections import deque

from fastapi import APIRouter, HTTPException
from openai import RateLimitError
from pydantic import BaseModel

from app.agents.guards import OUT_OF_DOMAIN
from app.agents.workflow import app_graph, initial_state

log = logging.getLogger(__name__)
router = APIRouter()

HISTORY_TURNS = 4          # previous question/answer pairs kept per session
MAX_SESSIONS = 500         # oldest sessions are dropped beyond this
_sessions: dict[str, deque] = {}
_sessions_lock = threading.Lock()


class ChatRequest(BaseModel):
    query: str
    context: str | None = None
    session_id: str = "default_session"


class ChatResponse(BaseModel):
    role: str
    text: str
    cypher: str | None = None
    latency: str
    highlighted_nodes: list[str] = []
    row_count: int | None = None
    truncated: bool = False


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

    if request.context:
        question = f"System Context: {request.context}\nUser Question: {question}"

    history = get_history(request.session_id)
    config = {"configurable": {"thread_id": request.session_id}}

    try:
        result = app_graph.invoke(initial_state(question, history), config=config)
    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="The language model's request limit has been reached. Please try again later.",
        )
    except Exception:
        log.exception("chat pipeline failed")
        raise HTTPException(status_code=500, detail="Something went wrong while answering. Please try again.")

    latency = f"{round((time.time() - start) * 1000)}ms"

    if not result.get("is_in_domain", False):
        remember(request.session_id, request.query, OUT_OF_DOMAIN)
        return ChatResponse(role="agent", text=OUT_OF_DOMAIN, cypher=None, latency=latency)

    answer = result.get("final_answer") or "Sorry, I couldn't generate an answer."
    remember(request.session_id, request.query, answer)

    return ChatResponse(
        role="agent",
        text=answer,
        cypher=result.get("generated_cypher") or None,
        latency=latency,
        highlighted_nodes=result.get("highlighted_ids") or [],
        row_count=result.get("row_count"),
        truncated=bool(result.get("truncated")),
    )
