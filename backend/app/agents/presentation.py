"""
Turns query rows into what the user sees, and checks the model's wording against those rows.
Pure functions: no LLM or database imports.
"""
import re
from typing import Any

SAMPLE_ROWS = 15    # rows the model reads; the user can open the full table

_DEVANAGARI = str.maketrans("०१२३४५६७८९", "0123456789")
_TOKEN = re.compile(r"[A-Za-z0-9]*\d[A-Za-z0-9]*(?:\.\d+)?")
_GROUPING = re.compile(r"(?<=\d),(?=\d{2,3}(?:\D|$))")
_LIST_MARKER = re.compile(r"^\s*\d{1,2}[.)]\s+", re.MULTILINE)

# Larger numbers written as words. Small ones ("two of them") are ordinary language and stay as they are.
_UNITS = {w: n for n, w in enumerate("one two three four five six seven eight nine".split(), 1)}
_TEENS = {w: n for n, w in enumerate(
    "eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 11)}
_TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD = re.compile(
    rf"\b(?:({'|'.join(_TEENS)})|({'|'.join(_TENS)})(?:[-\u2010\u2011 ]({'|'.join(_UNITS)}))?)\b", re.IGNORECASE)


def digits_for_words(text: str) -> str:
    """"Eighty-three orders" -> "83 orders", so the reader and the check both see a number."""
    def replace(m: re.Match) -> str:
        teen, ten, unit = (g.lower() if g else None for g in m.groups())
        return str(_TEENS[teen] if teen else _TENS[ten] + _UNITS.get(unit, 0))
    return _WORD.sub(replace, text)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def tokens(text: str) -> set[str]:
    """Every ID and number in a text, with thousands separators removed and digits normalised."""
    text = _GROUPING.sub("", text.translate(_DEVANAGARI))
    return set(_TOKEN.findall(text))


def _as_float(token: str) -> float | None:
    try:
        return float(token)
    except ValueError:
        return None


def unsupported_values(answer: str, rows: list[dict], *context: Any) -> list[str]:
    """
    IDs and numbers in the answer that appear neither in the rows nor in `context`
    (the question, the row count, totals). Anything returned here was made up or calculated by the model.
    """
    known: set[str] = set()

    def collect(value: Any) -> None:
        if isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)
        elif value is not None:
            known.update(tokens(str(value)))

    collect(rows)
    collect(list(context))
    known_lower = {k.lower() for k in known}
    numbers = [n for n in map(_as_float, known) if n is not None]

    bad = []
    for token in sorted(tokens(digits_for_words(_LIST_MARKER.sub("", answer)))):
        if token.lower() in known_lower:
            continue
        number = _as_float(token)
        if number is not None:
            decimals = len(token.split(".")[1]) if "." in token else 0
            # The same number written with fewer decimals is fine: 30079.43 -> 30079.4
            if any(abs(n - number) <= 0.5 * 10 ** -decimals + 1e-9 for n in numbers if n != int(n)) or number in numbers:
                continue
        bad.append(token)
    return bad


def states(answer: str, value: float) -> bool:
    """Whether the answer gives this number, in any formatting."""
    return any((n := _as_float(t)) is not None and abs(n - value) < 0.01 for t in tokens(answer))


def column_totals(rows: list[dict]) -> dict[str, float]:
    """Sums of the money and count columns, so the model never has to add anything up itself."""
    totals = {}
    for key in rows[0] if rows else ():
        values = [r.get(key) for r in rows]
        if key in ("amount", "orders", "invoices", "deliveries", "quantity") and all(_is_number(v) for v in values):
            totals[key] = round(sum(values), 2)
    return totals


def chart_from_rows(rows: list[dict], columns: tuple[str, str] | None = None) -> dict | None:
    """
    A bar chart built only from the rows. Without explicit columns, the rows must be exactly
    one text column and one number column; anything else is ambiguous, so no chart.
    """
    if not 2 <= len(rows) <= 20:
        return None
    if columns is None:
        keys = list(rows[0])
        if len(keys) != 2:
            return None
        text = [k for k in keys if all(isinstance(r.get(k), str) for r in rows)]
        number = [k for k in keys if all(_is_number(r.get(k)) for r in rows)]
        if len(text) != 1 or len(number) != 1:
            return None
        columns = (text[0], number[0])
    x, y = columns
    if not all(r.get(x) is not None and _is_number(r.get(y)) and r[y] >= 0 for r in rows):
        return None
    return {"x": x, "y": y, "points": [{"label": str(r[x]), "value": r[y]} for r in rows]}


def table_from_rows(rows: list[dict]) -> dict | None:
    """The rows as a plain table, or None when a cell is a whole record rather than a value."""
    if not rows:
        return None
    columns = list(rows[0])
    if any(isinstance(v, (dict, list, tuple)) for r in rows for v in r.values()):
        return None
    return {
        "columns": columns,
        "rows": [[v if v is None or isinstance(v, (str, int, float, bool)) else str(v) for v in
                  (r.get(c) for c in columns)] for r in rows],
    }


# Fixed replies: used when nothing should be left to the model's wording.
MESSAGES = {
    "off_topic": {
        "en": "This system is designed to answer questions related to the provided dataset only.",
        "hi": "यह सिस्टम केवल दिए गए डेटा से जुड़े सवालों के जवाब देता है।",
        "hinglish": "Yeh system sirf diye gaye data se jude sawaalon ke jawab deta hai.",
    },
    "unknown_record": {
        "en": "“{value}” is not in this dataset, so I can't answer that. Please check the ID or name.",
        "hi": "“{value}” इस डेटा में नहीं है, इसलिए मैं जवाब नहीं दे सकता। कृपया ID या नाम जाँचें।",
        "hinglish": "“{value}” is data mein nahi hai, isliye jawab nahi mil sakta. ID ya naam check karein.",
    },
    "no_rows": {
        "en": "No matching records were found in the data.",
        "hi": "डेटा में ऐसा कोई रिकॉर्ड नहीं मिला।",
        "hinglish": "Data mein aisa koi record nahi mila.",
    },
    "failed": {
        "en": "I couldn't turn that into a working query. Please try asking it another way.",
        "hi": "मैं इस सवाल के लिए सही क्वेरी नहीं बना सका। कृपया दूसरे तरीके से पूछें।",
        "hinglish": "Is sawaal ke liye sahi query nahi ban payi. Please doosre tareeke se poochein.",
    },
    "rows_only": {
        "en": "Matching rows found: {count}. My written summary didn't match the data, so here are the rows themselves.",
        "hi": "मिले हुए रिकॉर्ड: {count}। मेरा लिखा सारांश डेटा से मेल नहीं खाया, इसलिए नीचे सीधे रिकॉर्ड दिए गए हैं।",
        "hinglish": "Itne records mile: {count}. Mera likha summary data se match nahi hua, isliye seedhe records neeche hain.",
    },
}


def message(key: str, language: str, **values: Any) -> str:
    return MESSAGES[key].get(language, MESSAGES[key]["en"]).format(**values)
