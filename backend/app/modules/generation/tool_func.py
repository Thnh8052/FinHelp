"""The two tools of answer mode "tool" and the code behind them: `calculate` (one arithmetic expression) and `compare` (rank figures, order dates).
Nothing here calls a model; generation/calculator.py runs the conversation that offers them."""
import datetime
import json
import re
from typing import Any, Dict, Optional, Tuple

from app.modules.generation.answer_check.calculations import evaluate

CANNOT = "cannot evaluate: only numbers with + - * / and brackets; use `compare` to rank values or order dates"
CANNOT_COMPARE = "cannot compare: pass at least 2 items with plain numbers (or % / accounting parentheses) or YYYY-MM-DD dates; call `calculate` first for arithmetic"
TOOL = {"type": "function", "function": {
    "name": "calculate",
    "description": "Evaluate one arithmetic expression and return its value. Numbers may have thousands commas (1,185). Operators: + - * / and "
                   "brackets. A percent such as 12.5% is read as 0.125. Arithmetic only: use `compare` to rank values, pick the highest/lowest, "
                   "or order dates.",
    "parameters": {"type": "object", "properties": {"expression": {"type": "string", "description": "e.g. (1,185 + 454) / 1,513"}},
                   "required": ["expression"]}}}
COMPARE_TOOL = {"type": "function", "function": {
    "name": "compare",
    "description": "Rank two or more already-known numbers or ISO dates (YYYY-MM-DD) and identify the highest/lowest (or earliest/latest). "
                   "Pass plain numbers (thousands commas, accounting parentheses like (3,611), or % allowed) or YYYY-MM-DD dates only — "
                   "never arithmetic expressions (call `calculate` first if a figure must be computed).",
    "parameters": {"type": "object", "properties": {
        "items": {"type": "array", "minItems": 2, "items": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "description": "Short name of the entity, period, or line item"},
                "value": {"type": "string", "description": "Plain number (e.g. '4,033', '(3,611)', '6.85%') or ISO date 'YYYY-MM-DD'"},
            },
            "required": ["label", "value"],
        }}
    }, "required": ["items"]}}}
TOOLS = [TOOL, COMPARE_TOOL]

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PLAIN_NUM = re.compile(r"^(?P<neg>[-−])?\s*[$€£¥]?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)?$")
_PAREN_NUM = re.compile(r"^\(\s*[$€£¥]?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)?\s*\)$")


def _fmt_num(x: float) -> Any:
    v = round(x, 10)
    return int(v) if v.is_integer() else v


def _parse_compare_value(raw: Any) -> Optional[Tuple[str, Any, Any]]:
    """Return (kind: 'num'|'pct'|'date', sort_key, display_value), or None if invalid or an arithmetic expression."""
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return ("num", float(raw), _fmt_num(float(raw)))
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if _ISO_DATE.fullmatch(s):
        try:
            d = datetime.date.fromisoformat(s)
        except ValueError:
            return None
        return ("date", d, s)
    m = _PAREN_NUM.fullmatch(s)
    neg = bool(m)
    if not m:
        m = _PLAIN_NUM.fullmatch(s)
        neg = bool(m and m.group("neg"))
    if not m:
        return None
    try:
        val = float(m.group("num").replace(",", ""))
    except ValueError:
        return None
    if neg:
        val = -val
    if m.group("pct"):
        return ("pct", val, f"{_fmt_num(val)}%")
    return ("num", val, _fmt_num(val))


def run_compare(arguments: str) -> Dict[str, Any]:
    """Deterministic ranking / min-max / date ordering for 2+ plain values (never evaluates arithmetic)."""
    try:
        items = json.loads(arguments).get("items")
    except (ValueError, AttributeError):
        items = None
    if not isinstance(items, list) or len(items) < 2:
        return {"error": CANNOT_COMPARE}
    parsed = []
    kinds = set()
    for item in items:
        if not isinstance(item, dict):
            return {"error": CANNOT_COMPARE}
        label = str(item.get("label") or "").strip()
        got = _parse_compare_value(item.get("value"))
        if not label or got is None:
            return {"error": CANNOT_COMPARE}
        kind, key, disp = got
        kinds.add(kind)
        parsed.append((label, key, disp))
    if len(kinds) != 1:
        return {"error": CANNOT_COMPARE}
    kind = kinds.pop()
    if kind == "date":
        ordered = sorted(parsed, key=lambda x: x[1])
        chron = []
        for idx, (label, key, disp) in enumerate(ordered):
            rank = chron[-1]["rank"] if idx and key == ordered[idx - 1][1] else idx + 1
            chron.append({"rank": rank, "label": label, "date": disp})
        first_k, last_k = ordered[0][1], ordered[-1][1]
        earliest = [x[0] for x in ordered if x[1] == first_k]
        latest = [x[0] for x in ordered if x[1] == last_k]
        return {
            "earliest": earliest[0] if len(earliest) == 1 else earliest,
            "latest": latest[0] if len(latest) == 1 else latest,
            "span_days": (last_k - first_k).days,
            "chronological": chron,
        }
    ordered = sorted(parsed, key=lambda x: x[1], reverse=True)
    desc = []
    for idx, (label, key, disp) in enumerate(ordered):
        rank = desc[-1]["rank"] if idx and key == ordered[idx - 1][1] else idx + 1
        desc.append({"rank": rank, "label": label, "value": disp})
    top_k, bot_k = ordered[0][1], ordered[-1][1]
    highest = [x[0] for x in ordered if x[1] == top_k]
    lowest = [x[0] for x in ordered if x[1] == bot_k]
    return {
        "highest": highest[0] if len(highest) == 1 else highest,
        "lowest": lowest[0] if len(lowest) == 1 else lowest,
        "descending": desc,
    }


def run_tool(arguments: str) -> Dict[str, Any]:
    """The tool's reply to the model, from the JSON arguments it sent: {"value": number} or {"error": CANNOT}."""
    try:
        expression = json.loads(arguments).get("expression", "")
    except (ValueError, AttributeError):
        expression = ""
    got = evaluate(expression, fraction=True) if isinstance(expression, str) and expression else None
    if got is None:
        return {"error": CANNOT}
    value = round(got[0], 10)
    # a whole result goes as an int: "4346.0" was copied as "4,346.0" (Vietnamese "4,346,0") in 57 of 200 Gold v2 answers (demo check 10/12)
    return {"value": int(value) if value.is_integer() else value}


def dispatch_tool(name: str, arguments: str) -> Dict[str, Any]:
    if name == "calculate":
        return run_tool(arguments)
    if name == "compare":
        return run_compare(arguments)
    return {"error": f"unknown tool: {name}"}
