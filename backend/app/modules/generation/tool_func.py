"""The two tools of answer mode "tool" and the code behind them: `calculate` (one arithmetic expression) and `compare` (rank figures, order dates).
Nothing here calls a model; generation/calculator.py runs the conversation that offers them."""
import datetime
import json
import re
from typing import Any, Dict, Optional, Tuple

from app.modules.generation.answer_check.calculations import evaluate

CANNOT = "cannot evaluate: only numbers with + - * / and brackets; use `compare` to rank values or order dates"
CANNOT_COMPARE = "cannot compare: pass at least 2 items with plain numbers (or % / accounting parentheses) or YYYY-MM-DD dates; call `calculate` first for arithmetic"
CANNOT_COMPARE_SCALE = "cannot compare: the items are in different scales; write every value with its own scale, e.g. '322 million'"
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
                   "Pass numbers as printed (thousands commas, accounting parentheses like (3,611), or % allowed), each with its scale when the scales "
                   "differ (322 million), or YYYY-MM-DD dates — "
                   "never arithmetic expressions (call `calculate` first if a figure must be computed).",
    "parameters": {"type": "object", "properties": {
        "items": {"type": "array", "minItems": 2, "items": {
            "type": "object",
            "properties": {
                "label": {"type": "string", "description": "Short name of the entity, period, or line item"},
                "value": {"type": "string", "description": "Number as printed (e.g. '4,033', '(3,611)', '6.85%', '322 million') or ISO date 'YYYY-MM-DD'"},
            },
            "required": ["label", "value"],
        }}
    }, "required": ["items"]}}}
TOOLS = [TOOL, COMPARE_TOOL]

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NUM = r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"  # after _in_english
_PLAIN_NUM = re.compile(rf"^(?P<neg>[-−])?\s*[$€£¥]?\s*{_NUM}\s*(?P<pct>%)?$")
_PAREN_NUM = re.compile(rf"^\(\s*[$€£¥]?\s*{_NUM}\s*(?P<pct>%)?\s*\)$")

# 14/12, FinanceBench 02416: 2.0 and 11.2 (billions) were ranked below 322 (millions) as bare numbers. The tool's description asks for the scale
# since 23/12, but a model may leave it out, so the scale is read where it is written: in the value, else in the label, else in the excerpts. Never guessed, and the text the model gets is unchanged.
SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
_SCALE_WORDS = {**{w: w for w in SCALES}, "nghìn tỷ": "trillion", "nghìn": "thousand", "ngàn": "thousand", "triệu": "million", "tỷ": "billion", "tỉ": "billion"}
_SCALE = "(" + "|".join(_SCALE_WORDS) + ")"
_VALUE_SCALE = re.compile(rf"^(.*\d\s*\)?)\s*{_SCALE}(\s*\))?$", re.I)
_LABEL_SCALE = re.compile(rf"(?<!\w){_SCALE}s?(?!\w)", re.I)


def _fmt_num(x: float) -> Any:
    v = round(x, 10)
    return int(v) if v.is_integer() else v


_MONEY = re.compile(r"(?<![A-Za-z])(?:US|CA|C|AU|A|HK|NZ|S)?\$|[€£¥₫]|(?<!\w)(?:USD|EUR|GBP|JPY|CNY|RMB|VND|VNĐ|CAD|AUD|CHF|KRW|INR|HKD|SGD|NZD|SEK|đồng)(?!\w)")
_EN_NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_VI_NUM = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+")
_VI_ONLY = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:\.\d{3}){2,}|\d+,\d{1,2})(?![\d.,]?\d)")
_EN_ONLY = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:,\d{3}){2,}|\d+\.\d{1,2})(?![\d.,]?\d)")


def _in_english(text: str, source: str) -> str:
    """The figure without its currency, its marks as Python reads them: 1.234.567,8 -> 1234567.8. "1.234" is one thousand in a Vietnamese report and a
    decimal in an English one: the excerpts that print it tell which; printed nowhere, it is the model's own, in the English format."""
    text = _MONEY.sub("", text).strip()
    m = re.search(r"\d(?:[\d.,]*\d)?", text)
    if not m or not _VI_NUM.fullmatch(m[0]):
        return text
    if _EN_NUM.fullmatch(m[0]) and not m[0].startswith("0,"):
        pages = [p for p in source.split("--- Excerpt [") if re.search(rf"(?<![\d.,]){re.escape(m[0])}(?![\d.,]?\d)", p)]
        if m[0].startswith("0.") or sum(len(_VI_ONLY.findall(p)) for p in pages) <= sum(len(_EN_ONLY.findall(p)) for p in pages):
            return text
    return text[:m.start()] + m[0].replace(".", "").replace(",", ".") + text[m.end():]


def _parse_compare_value(raw: Any, source: str = "") -> Optional[Tuple[str, Any, Any]]:
    """Return (kind: 'num'|'pct'|'date', sort_key, display_value), or None if invalid or an arithmetic expression."""
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return ("num", float(raw), _fmt_num(float(raw)))
    if not isinstance(raw, str):
        return None
    s = _in_english(raw, source)
    if s.startswith("(") and s.endswith(")%"):  # "(6.4)%" as reports print it = "(6.4%)"
        s = s[:-2] + "%)"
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


def _scale_in_source(value: Any, source: str) -> Optional[str]:
    """The scale the excerpts print after this figure, only when every place that prints the figure gives the same one."""
    num = re.search(_NUM, str(value))
    if not num or not source:
        return None
    found = re.findall(rf"(?<![\d.,]){re.escape(num.group())}(?![\d%]|[.,]\d)(?:[\s-]*{_SCALE}(?!\w))?", source, re.I)
    scales = {_SCALE_WORDS.get(word.lower()) for word in found}
    return scales.pop() if len(scales) == 1 else None


def run_compare(arguments: str, source: str = "") -> Dict[str, Any]:
    """Deterministic ranking / min-max / date ordering for 2+ plain values (never evaluates arithmetic). Figures in different scales are converted
    before ranking; `source`: the excerpts the model read, where a scale it left out is looked up."""
    try:
        items = json.loads(arguments).get("items")
    except (ValueError, AttributeError):
        items = None
    if not isinstance(items, list) or len(items) < 2:
        return {"error": CANNOT_COMPARE}
    parsed, scales, written = [], [], False
    kinds = set()
    for item in items:
        if not isinstance(item, dict):
            return {"error": CANNOT_COMPARE}
        label = str(item.get("label") or "").strip()
        value, scale = item.get("value"), None
        with_scale = _VALUE_SCALE.match(value.strip()) if isinstance(value, str) else None
        if with_scale:
            value, scale, written = with_scale[1] + (with_scale[3] or ""), _SCALE_WORDS[with_scale[2].lower()], True
        got = _parse_compare_value(value, source)
        if not label or got is None or (scale and got[0] != "num"):
            return {"error": CANNOT_COMPARE}
        kind, key, disp = got
        if kind == "num" and not scale:
            named = {_SCALE_WORDS[w.lower()] for w in _LABEL_SCALE.findall(label)}
            scale = named.pop() if len(named) == 1 else _scale_in_source(value, source)
        kinds.add(kind)
        parsed.append((label, key, disp))
        scales.append(scale)
    if len(kinds) != 1:
        return {"error": CANNOT_COMPARE}
    if written or len(set(scales) - {None}) > 1:
        if any(s is None and key for s, (_, key, _) in zip(scales, parsed)):  # zero needs no scale
            return {"error": CANNOT_COMPARE_SCALE}
        parsed = [(label, key * SCALES[s], f"{disp} {s}") if s else (label, key, disp) for s, (label, key, disp) in zip(scales, parsed)]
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


def dispatch_tool(name: str, arguments: str, source: str = "") -> Dict[str, Any]:
    if name == "calculate":
        return run_tool(arguments)
    if name == "compare":
        return run_compare(arguments, source)
    return {"error": f"unknown tool: {name}"}
