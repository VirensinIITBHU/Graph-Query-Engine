"""
Pure helpers for the query agent: read-only checks, row limits and grounded highlighting.

No LLM or database imports here, so these can be unit-tested offline.
"""
import re
from typing import Any, Iterable

OUT_OF_DOMAIN = "This system is designed to answer questions related to the provided dataset only."
DEFAULT_LIMIT = 50
MAX_HIGHLIGHTS = 200

# Whole-word match only, so identifiers such as OFFSET or SETTLED are not blocked.
FORBIDDEN_KEYWORDS = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|DROP|SET|REMOVE|CALL|LOAD|FOREACH|GRANT|DENY|REVOKE|ALTER)\b",
    re.IGNORECASE,
)
ALLOWED_START = re.compile(r"\s*(MATCH|OPTIONAL|WITH|UNWIND|RETURN)\b", re.IGNORECASE)
LIMIT_PATTERN = re.compile(r"\bLIMIT\s+(\d+)", re.IGNORECASE)


def clean_cypher(cypher: str) -> str:
    """Strip markdown fences and trailing semicolons the model sometimes adds."""
    text = cypher.replace("```cypher", "").replace("```", "").strip()
    return text.rstrip(";").strip()


def check_read_only(cypher: str) -> str | None:
    """Return a human-readable problem if the query is not a plain read, else None."""
    if not cypher:
        return "The query is empty."
    match = FORBIDDEN_KEYWORDS.search(cypher)
    if match:
        return f"The query uses {match.group(1).upper()}, which is not allowed. Only read queries are permitted."
    if not ALLOWED_START.match(cypher):
        return "The query must start with MATCH, OPTIONAL MATCH, WITH, UNWIND or RETURN."
    return None


def ensure_limit(cypher: str, default: int = DEFAULT_LIMIT) -> str:
    """Append a LIMIT when the query has none, so no request can dump the whole graph."""
    if LIMIT_PATTERN.search(cypher):
        return cypher
    return f"{cypher}\nLIMIT {default}"


def effective_limit(cypher: str, default: int = DEFAULT_LIMIT) -> int:
    """The LIMIT that applies to the query's final result."""
    matches = LIMIT_PATTERN.findall(cypher)
    return int(matches[-1]) if matches else default


def ids_in_rows(rows: Iterable[Any], known_ids: set[str]) -> list[str]:
    """
    Node IDs that appear in the query results. Highlights come from here, not from the
    answer text, so the graph only lights up nodes the database actually returned.
    """
    found: list[str] = []
    seen: set[str] = set()

    def walk(value: Any) -> None:
        if len(found) >= MAX_HIGHLIGHTS:
            return
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)
        elif isinstance(value, (str, int)):
            key = str(value)
            if key in known_ids and key not in seen:
                seen.add(key)
                found.append(key)

    for row in rows:
        walk(row)
    return found


def nodes_in_rows(rows: Iterable[Any], id_to_label: dict[str, str]) -> list[dict[str, str]]:
    """Like ids_in_rows, but each node comes back with its label, for the graph UI."""
    return [{"id": node_id, "label": id_to_label[node_id]} for node_id in ids_in_rows(rows, set(id_to_label))]
