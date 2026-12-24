"""
Adding records while the app runs: read a file, check every row, then update the graph.

An import is all or nothing. Rows are merged with everything loaded so far and the links are worked out again
from the full set, so files can arrive in any order and the result equals a fresh seed of the same rows.
"""
import csv
import io
import json
import logging
import math
import os
import re
import threading
import uuid
from datetime import date

from app.services import dataset
from app.services.dataset import NUMERIC_FIELDS, TABLES
from app.services.gds_analytics import GraphAnalyticsEngine
from app.services.graph_builder import GraphBuilder

log = logging.getLogger(__name__)

MAX_ROWS = 20_000
MAX_PROBLEMS = 20
CURRENCY = "INR"  # amounts are added up without conversion, so a second currency would make totals wrong

_lock = threading.Lock()
_revision = uuid.uuid4().hex


class ImportProblem(Exception):
    """The file cannot be imported. `problems` lists what to fix, in words for the user."""

    def __init__(self, message: str, problems: list[str] | None = None):
        super().__init__(message)
        self.problems = problems or []


def revision() -> str:
    """Changes whenever the data does. Open pages compare it to know when to refresh."""
    return _revision


# ---- Reading ----

def _objects(value, where: str) -> list[dict]:
    rows = value if isinstance(value, list) else [value]
    if not all(isinstance(r, dict) for r in rows):
        raise ImportProblem(f"{where} must be a list of records, each with named fields.")
    return rows


def _parse_json(text: str) -> dict[str | None, list[dict]]:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        rows = []
        for number, line in enumerate(text.splitlines(), 1):  # perhaps JSON Lines: one record per line
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    if rows:
                        raise ImportProblem(f"Line {number} is not valid JSON.") from None
                    raise ImportProblem(f"This is not valid JSON (line {exc.lineno}: {exc.msg}).") from None
        return {None: _objects(rows, "The file")}
    if isinstance(value, dict) and value and all(isinstance(v, list) for v in value.values()):
        unknown = [name for name in value if name not in TABLES]
        if unknown:
            raise ImportProblem(f"Unknown table: {', '.join(unknown)}.", [f"Use one of: {', '.join(TABLES)}."])
        return {name: _objects(rows, name) for name, rows in value.items()}
    return {None: _objects(value, "The file")}


def _parse_csv(text: str) -> dict[str | None, list[dict]]:
    first = text.lstrip().split("\n", 1)[0]
    delimiter = max(",;\t", key=first.count)
    try:
        lines = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter, strict=True) if any(c.strip() for c in r)]
    except csv.Error as exc:
        raise ImportProblem(f"This CSV cannot be read: {exc}.") from None
    if not lines:
        return {None: []}
    header = [h.strip() for h in lines[0]]
    if len(set(header)) != len(header):
        raise ImportProblem("Two columns have the same name.")
    wrong = [f"Row {n} has {len(r)} values, but there are {len(header)} columns."
             for n, r in enumerate(lines[1:], 1) if len(r) != len(header)]
    if wrong:
        raise ImportProblem("Some rows do not match the header.", wrong[:MAX_PROBLEMS])
    # An empty cell means "not given", so it never erases a value that is already there.
    return {None: [{h: c.strip() for h, c in zip(header, r) if h and c.strip()} for r in lines[1:]]}


def parse(body: bytes, kind: str) -> dict[str | None, list[dict]]:
    """Rows by table name. The name is None when the file does not say which table it holds."""
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportProblem("The file is not UTF-8 text. Save a spreadsheet as “CSV UTF-8” first.") from None
    if not text.strip():
        raise ImportProblem("The file is empty.")
    found = _parse_csv(text) if kind == "csv" else _parse_json(text)
    count = sum(len(rows) for rows in found.values())
    if not count:
        raise ImportProblem("There are no records in this file.")
    if count > MAX_ROWS:
        raise ImportProblem(f"The file has {count} records; the limit is {MAX_ROWS} at a time.")
    return found


# ---- Checking ----

def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _matched_columns(table: str, rows: list[dict]) -> dict[str, str]:
    """The file's column names -> ours. "Sales Order" and "sales_order" both mean salesOrder."""
    ours = {_plain(c): c for c in dataset.columns(table)}
    names = dict.fromkeys(name for row in rows for name in row)
    return {name: ours[_plain(name)] for name in names if _plain(name) in ours}


def detect_table(rows: list[dict]) -> str:
    scores = {}
    for name, table in TABLES.items():
        matched = set(_matched_columns(name, rows).values())
        if set(table.key) <= matched:
            scores[name] = len(matched)
    best = [name for name, score in scores.items() if score == max(scores.values())]
    if len(best) != 1:
        raise ImportProblem("The columns do not show what kind of records these are. Choose the type yourself.")
    return best[0]


def _value(column: str, value, is_flag: bool):
    """One cell in the type the graph expects. Raises ValueError with the reason."""
    if value is None or value == "":
        return value
    if column in NUMERIC_FIELDS:
        try:
            number = math.nan if isinstance(value, bool) else float(value)
        except (TypeError, ValueError):
            number = math.nan
        if not math.isfinite(number):
            raise ValueError(f"{value!r} is not a plain number (use 1234.50, without commas or symbols)")
        return number
    if is_flag:
        flag = {"true": True, "1": True, "false": False, "0": False}.get(str(value).strip().lower())
        if flag is None:
            raise ValueError(f"{value!r} must be true or false")
        return flag
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    if re.fullmatch(r"\d(\.\d+)?[eE]\+?\d+", text):
        raise ValueError(f"{text!r} was shortened by a spreadsheet; format the column as text and export again")
    if column.endswith("Date"):
        try:
            date.fromisoformat(text[:10])
        except ValueError:
            raise ValueError(f"{text!r} is not a date like 2025-04-30") from None
        return f"{text}T00:00:00.000Z" if len(text) == 10 else text
    if "currency" in column.lower() and column not in NUMERIC_FIELDS and text != CURRENCY:
        raise ValueError(f"{text!r} is not supported: amounts are added up as {CURRENCY}")
    return text


def _check_rows(table: str, raw: list[dict], current: dict[tuple, dict]) -> tuple[list[dict], list[str], list[str]]:
    """(rows ready to store, problems, column names that were left out)"""
    spec, flags = TABLES[table], dataset.columns(table)
    names = _matched_columns(table, raw)
    ignored = list(dict.fromkeys(n for row in raw for n in row if n not in names))
    rows, problems, seen = [], [], {}
    for number, source in enumerate(raw, 1):
        where, row, bad = f"{spec.title}, row {number}", {}, False
        for name, value in source.items():
            if name in names:
                try:
                    row[names[name]] = _value(names[name], value, flags[names[name]])
                except ValueError as exc:
                    problems.append(f"{where}: {names[name]} {exc}.")
                    bad = True
        if bad:
            continue
        missing = [k for k in spec.key if row.get(k) in (None, "")]
        if not missing:
            key = dataset.row_key(table, row)
            full = {**current.get(key, {}), **seen.get(key, {}), **row}
            seen[key] = full
            missing = [c for c in spec.required if full.get(c) in (None, "")]
        if missing:
            problems.append(f"{where}: {', '.join(missing)} is missing.")
            continue
        rows.append(row)
    return rows, problems, ignored


def _waiting(tables: dict[str, dict], incoming: dict[str, list[dict]]) -> list[str]:
    """Links that cannot be made yet because the other record has not been loaded."""
    notes = []
    for table, rows in incoming.items():
        for column, target in TABLES[table].refs.items():
            known = {key[0] for key in tables[target]}
            lost = sorted({row[column] for row in rows if row.get(column)} - known)
            if lost:
                shown = ", ".join(lost[:5]) + (f" and {len(lost) - 5} more" if len(lost) > 5 else "")
                notes.append(f"{TABLES[table].title}: {column} {shown} not found in {TABLES[target].title}. "
                             "The link will appear once that is imported.")
    return notes


# ---- Importing ----

def _write_store(incoming: dict[str, list[dict]]) -> list[tuple]:
    """Write the new contents of the import folder next to the current files; they are swapped in after the commit."""
    dataset.IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    swaps = []
    for table, rows in incoming.items():
        path = dataset.IMPORT_DIR / f"{table}.jsonl"
        temp = path.with_suffix(".tmp")
        merged = dataset.merge(table, dataset.imported_rows(table), rows).values()
        temp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in merged), encoding="utf-8")
        swaps.append((temp, path))
    return swaps


def run_import(found: dict[str | None, list[dict]], table: str | None = None, dry_run: bool = False) -> dict:
    """Check the rows and, unless this is a dry run, add them to the graph. Returns a summary for the user."""
    global _revision
    if None in found:
        found = {table or detect_table(found[None]): found[None]}
    elif table and set(found) != {table}:
        raise ImportProblem("This file names its own tables. Leave the record type on automatic.")

    with _lock:
        tables = {t: dataset.merge(t, dataset.sample_rows(t), dataset.imported_rows(t)) for t in TABLES}
        incoming, problems, summary = {}, [], []
        for name, raw in found.items():
            if not raw:
                continue
            rows, wrong, ignored = _check_rows(name, raw, tables[name])
            problems += wrong
            before = tables[name]
            changed = dataset.merge(name, before.values(), rows)
            touched = {dataset.row_key(name, r) for r in rows}
            new = sum(k not in before for k in touched)
            same = sum(k in before and before[k] == changed[k] for k in touched)
            summary.append({
                "table": name, "title": TABLES[name].title, "rows": len(raw), "new": new,
                "updated": len(touched) - new - same, "unchanged": same, "ignored_columns": ignored,
                "preview": rows[:5],
            })
            incoming[name], tables[name] = rows, changed
        if problems:
            more = len(problems) - MAX_PROBLEMS
            raise ImportProblem(
                f"{len(problems)} problem{'s' if len(problems) > 1 else ''} found. Nothing was imported.",
                problems[:MAX_PROBLEMS] + ([f"…and {more} more."] if more > 0 else []))
        result = {"imported": False, "tables": summary, "warnings": _waiting(tables, incoming)}
        if dry_run:
            return result

        swaps = _write_store(incoming)
        try:
            GraphBuilder().load({t: list(rows.values()) for t, rows in tables.items()}, stamp=True)
        except Exception:
            for temp, _ in swaps:
                temp.unlink(missing_ok=True)
            raise
        for temp, path in swaps:
            os.replace(temp, path)
        try:
            GraphAnalyticsEngine().run_all_analytics()
        except Exception:
            log.exception("Analytics failed after an import")
            result["warnings"].append("The records were added, but the network scores could not be updated.")
        _revision = uuid.uuid4().hex
        result["imported"] = True
    log.info("Imported %s", {s["table"]: s["rows"] for s in summary})
    return result
