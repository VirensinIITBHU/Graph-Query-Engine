"""
Pure helpers for the query agent: read-only checks, row limits and grounded highlighting.

No LLM or database imports here, so these can be unit-tested offline.
"""
import re
from typing import Any, Iterable

DEFAULT_LIMIT = 50
MAX_LIMIT = 200
MAX_HIGHLIGHTS = 200

# Whole-word match only, so identifiers such as OFFSET or SETTLED are not blocked.
FORBIDDEN_KEYWORDS = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|DROP|SET|REMOVE|CALL|LOAD|FOREACH|GRANT|DENY|REVOKE|ALTER)\b",
    re.IGNORECASE,
)
# Two orders can cost the same: summing distinct amounts silently drops one of them.
DISTINCT_SUM = re.compile(r"\b(SUM|AVG)\s*\(\s*DISTINCT\b", re.IGNORECASE)
ALLOWED_START = re.compile(r"\s*(MATCH|OPTIONAL|WITH|UNWIND|RETURN)\b", re.IGNORECASE)
# Only a LIMIT at the very end caps the result; one inside a WITH does not.
FINAL_LIMIT = re.compile(r"\bLIMIT\s+(\d+)\s*$", re.IGNORECASE)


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
    """Make sure the query ends with a sensible LIMIT, so no request can dump the whole graph."""
    match = FINAL_LIMIT.search(cypher)
    if match is None:
        return f"{cypher}\nLIMIT {default}"
    if int(match.group(1)) > MAX_LIMIT:
        return f"{cypher[:match.start()]}LIMIT {MAX_LIMIT}"
    return cypher


def effective_limit(cypher: str, default: int = DEFAULT_LIMIT) -> int:
    """The LIMIT that applies to the query's final result."""
    match = FINAL_LIMIT.search(cypher)
    return int(match.group(1)) if match else default


def unknown_names(notifications: Iterable[dict] | None) -> str | None:
    """
    Neo4j runs a query that uses a label, link or property that does not exist, and quietly returns
    nothing. It does attach a warning, which this turns into an error the model can fix.
    """
    problems = [
        n.get("description", "") for n in notifications or []
        if re.search(r"Unknown(Label|RelationshipType|PropertyKey)", n.get("code", ""))
    ]
    return " ".join(problems) or None


def wrong_totals(cypher: str) -> str | None:
    """Catch a query that is valid but adds up money incorrectly."""
    if DISTINCT_SUM.search(cypher):
        return ("sum(DISTINCT x) and avg(DISTINCT x) drop records that share the same amount. "
                "First reduce to one row per record using WITH DISTINCT node, then use sum(node.property).")
    return None


def tidy_numbers(rows: list[dict]) -> list[dict]:
    """Remove floating-point noise: 749.9000000001 becomes 749.9."""
    return [{k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in rows]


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
        # IDs are always text. A number that looks like an ID is a count or an amount.
        elif isinstance(value, str) and value in known_ids and value not in seen:
            seen.add(value)
            found.append(value)

    for row in rows:
        walk(row)
    return found


def nodes_in_rows(rows: Iterable[Any], id_to_label: dict[str, str]) -> list[dict[str, str]]:
    """Like ids_in_rows, but each node comes back with its label, for the graph UI."""
    return [{"id": node_id, "label": id_to_label[node_id]} for node_id in ids_in_rows(rows, set(id_to_label))]
