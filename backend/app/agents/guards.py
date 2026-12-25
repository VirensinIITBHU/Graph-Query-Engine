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


# Text in quotes, names in backticks, and comments. Matched together, left to right, so a quote inside a
# comment (or // inside a quoted text) is read the way Neo4j reads it.
QUOTED_OR_COMMENT = re.compile(
    r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`[^`]*`|//[^\n]*|/\*.*?\*/""", re.DOTALL)


def strip_comments(cypher: str) -> str:
    """Remove comments. A LIMIT inside one does not limit anything, and one after the LIMIT would hide it."""
    return QUOTED_OR_COMMENT.sub(lambda m: " " if m.group().startswith("/") else m.group(), cypher)


def clean_cypher(cypher: str) -> str:
    """Strip markdown fences, comments, a lead-in line ("Here is the query:") and trailing semicolons the model sometimes adds."""
    text = cypher.replace("```cypher", "").replace("```", "")
    text = strip_comments(text).strip()
    lines = text.splitlines()
    while len(lines) > 1 and not ALLOWED_START.match(lines[0]):
        lines.pop(0)
    return "\n".join(lines).strip().rstrip(";").strip()


def check_read_only(cypher: str) -> str | None:
    """Return a human-readable problem if the query is not a plain read, else None."""
    if not cypher:
        return "The query is empty."
    if "\\u" in cypher:
        # Neo4j may decode these before reading the query, so they could hide a quote or a keyword.
        return "The query uses a \\u escape. Write the character itself instead."
    # Quoted text is data: a product called 'Gift Set' is not a SET clause.
    match = FORBIDDEN_KEYWORDS.search(QUOTED_OR_COMMENT.sub(" ", cypher))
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


# Every relationship type and the labels it goes from and to, as the loader creates them.
RELATIONSHIPS: dict[str, tuple[str, str]] = {
    "PLACED": ("Customer", "SalesOrder"),
    "CONTAINS": ("SalesOrder", "Product"),
    "FULFILLS": ("Delivery", "SalesOrder"),
    "SHIPS_FROM": ("Delivery", "Plant"),
    "BILLED_FOR": ("BillingDocument", "Delivery"),
    "BILLS_PRODUCT": ("BillingDocument", "Product"),
    "POSTED_TO": ("BillingDocument", "JournalEntry"),
    "CANCELS": ("BillingDocument", "BillingDocument"),
}
# A variable given a label anywhere in the query: (d:Delivery ...
LABELLED_VARIABLE = re.compile(r"\(\s*(\w+)\s*:\s*(\w+)")
# One hop: a node, a typed relationship with its arrows, and (looked ahead, so hops can chain) the next node.
HOP = re.compile(
    r"\(\s*(\w*)\s*(?::\s*(\w+))?[^()]*\)\s*(<?)-\[\s*\w*\s*:\s*(\w+)[^\]]*\]-(>?)"
    r"\s*(?=\(\s*(\w*)\s*(?::\s*(\w+))?)"
)


def wrong_directions(cypher: str) -> str | None:
    """
    Catch a relationship drawn backwards, or between the wrong labels. Neo4j runs such a query
    without a warning and returns no rows, so without this check nothing tells the model to try again.
    Only hops whose two labels are both known are checked.
    """
    labels = {var: label for var, label in LABELLED_VARIABLE.findall(cypher)}
    problems: list[str] = []
    for left_var, left_label, back, rel, forward, right_var, right_label in HOP.findall(cypher):
        expected = RELATIONSHIPS.get(rel)
        left = left_label or labels.get(left_var)
        right = right_label or labels.get(right_var)
        if expected is None or not left or not right or bool(back) == bool(forward):
            continue  # unknown type (reported by Neo4j), unknown label, or no direction given
        start, end = (left, right) if forward else (right, left)
        if (start, end) == expected:
            continue
        drawn = f"({left})-[:{rel}]->({right})" if forward else f"({left})<-[:{rel}]-({right})"
        how = "is backwards" if (end, start) == expected else "joins the wrong labels"
        problem = f"{drawn} {how}: it always goes ({expected[0]})-[:{rel}]->({expected[1]})."
        if problem not in problems:
            problems.append(problem)
    return " ".join(problems) or None


def fix_directions(cypher: str) -> str:
    """
    Turn round every relationship drawn backwards between two known labels. Each relationship type goes
    one way only, so a backwards arrow has exactly one correct reading and needs no new attempt.
    Hops between the wrong labels are left as they are for wrong_directions to report.
    """
    labels = {var: label for var, label in LABELLED_VARIABLE.findall(cypher)}
    edits: list[tuple[int, int, str]] = []  # (start, end, replacement), applied from the end
    for m in HOP.finditer(cypher):
        left_var, left_label, back, rel, forward, right_var, right_label = m.groups()
        expected = RELATIONSHIPS.get(rel)
        left = left_label or labels.get(left_var)
        right = right_label or labels.get(right_var)
        if expected is None or not left or not right or bool(back) == bool(forward):
            continue
        start, end = (left, right) if forward else (right, left)
        if (end, start) != expected or (start, end) == expected:
            continue
        if forward:   # (a)-[:R]->(b)  becomes  (a)<-[:R]-(b)
            edits += [(m.start(3), m.start(3), "<"), (m.start(5), m.end(5), "")]
        else:         # (a)<-[:R]-(b)  becomes  (a)-[:R]->(b)
            edits += [(m.start(3), m.end(3), ""), (m.start(5), m.start(5), ">")]
    for begin, finish, text in sorted(edits, reverse=True):
        cypher = cypher[:begin] + text + cypher[finish:]
    return cypher


# The target of a CANCELS link: (x)<-[:CANCELS]- or -[:CANCELS]->(x
CANCELLED_TARGET = re.compile(r"\(\s*(\w+)[^()]*\)\s*<-\[[^\]]*:\s*CANCELS\b|CANCELS\b[^\]]*\]->\s*\(\s*(\w+)")
# The source of a CANCELS link, which is always a cancellation document: (x)-[:CANCELS]-> or <-[:CANCELS]-(x
CANCELLING_SOURCE = re.compile(r"\(\s*(\w+)[^()]*\)\s*-\[[^\]]*:\s*CANCELS\b[^\]]*\]->|<-\[[^\]]*:\s*CANCELS\b[^\]]*\]-\s*\(\s*(\w+)")
# A variable said to be a cancellation: (x:BillingDocument {kind: 'cancellation'}) or x.kind = 'cancellation'
CANCELLATION_KIND = re.compile(
    r"\(\s*(\w+)\s*(?::\s*\w+)?\s*\{[^}]*\bkind\s*:\s*['\"]cancellation['\"]|\b(\w+)\.kind\s*=\s*['\"]cancellation['\"]")


def _status_filter(var: str, value: str = r"[^'\"]*") -> re.Pattern:
    """var.status = '...' or (var:Label {... status: '...'}), for the given value."""
    return re.compile(
        rf"\b{var}\.status\s*=\s*['\"]{value}['\"]"
        rf"|\(\s*{var}\s*(?::\s*\w+)?\s*\{{[^}}]*\bstatus\s*:\s*['\"]{value}['\"]"
    )


def impossible_filters(cypher: str) -> str | None:
    """
    Catch a filter the data can never meet; such a query runs fine and quietly finds nothing.
    - An invoice that a cancellation CANCELS always has status 'cancelled', never 'valid'.
    - A cancellation document has no status at all: only invoices do.
    """
    # Only required MATCH patterns count: OPTIONAL MATCH and WHERE NOT (...) do not force the link to exist.
    text = re.sub(r"\bOPTIONAL\s+MATCH\b", "OPTIONAL_MATCH", cypher, flags=re.IGNORECASE)
    clauses = re.split(r"\b(?=OPTIONAL_MATCH|MATCH|WHERE|WITH|RETURN|UNWIND|ORDER\s+BY)\b", text, flags=re.IGNORECASE)
    required = " ".join(c for c in clauses if re.match(r"MATCH\b", c, re.IGNORECASE))

    for var in sorted({a or b for a, b in CANCELLING_SOURCE.findall(required)}
                      | {a or b for a, b in CANCELLATION_KIND.findall(cypher)}):
        if _status_filter(var).search(cypher):
            return (f"{var} is a cancellation document, and cancellations have no status (only invoices do). "
                    f"A status filter on {var} can never match: remove it, or put it on the invoice that {var} CANCELS.")
    for var in sorted({a or b for a, b in CANCELLED_TARGET.findall(required)}):
        if _status_filter(var, "valid").search(cypher):
            return (f"{var} is the target of CANCELS, so its status is always 'cancelled'. "
                    f"Filtering it on status = 'valid' can never match: remove that filter.")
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
