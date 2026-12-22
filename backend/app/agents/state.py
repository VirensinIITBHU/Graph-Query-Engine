from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class GraphQAState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    original_question: str
    history: str                      # earlier turns of this chat, as context for follow-ups only
    is_in_domain: bool
    generated_cypher: str
    db_results: List[Dict[str, Any]]
    row_count: int
    truncated: bool                   # True when the result hit its LIMIT, so it is only partial
    highlighted_nodes: List[Dict[str, str]]  # {id, label} for nodes that actually appear in db_results
    error_message: str
    retry_count: int
    final_answer: str
