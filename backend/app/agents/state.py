from typing import Any, Dict, List, Optional, TypedDict


class GraphQAState(TypedDict):
    original_question: str
    history: str                      # earlier turns of this chat, as context for follow-ups only
    is_in_domain: bool
    language: str                     # en, hi (Devanagari) or hinglish
    query_name: Optional[str]         # the verified query in use; None when the model writes its own
    query_params: Dict[str, Any]
    generated_cypher: str
    db_results: List[Dict[str, Any]]
    row_count: int
    truncated: bool                   # True when the result hit its LIMIT, so it is only partial
    highlighted_nodes: List[Dict[str, str]]  # {id, label} for nodes that actually appear in db_results
    error_message: str
    retry_count: int
    problems: List[str]               # what was wrong with each earlier attempt, shown to the model on retry
    empty_rechecked: bool             # an AI-written query found nothing and was sent back once to check
    final_answer: str
    checked: bool                     # every ID and number in the answer was found in the rows
