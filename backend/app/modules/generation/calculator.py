"""Answer mode "tool" (settings.ANSWER_MODE, VT-12 08/12/2026): the answer call with thinking off and a `calculate` tool, so the arithmetic the model
cannot do without thinking (VT-01: 5 of 18 errors were wrong divisions) is done by code. The tool evaluates with answer_check/calculations.evaluate:
numbers, + - * /, brackets and percents through Python's own parser, nothing the model writes is ever executed.

The first round must call the tool (tool_choice "required": without it the model skipped the tool on 23 of 39 questions and wrote its own sums);
at most MAX_TOOL_ROUNDS rounds may call it, then the model has to write. A hidden plan before the tool (VT-12f) fixed a few ambiguous questions but
cost one more round, which came too soon for the API's cache: the owner chose this version without it (08/12, 0.0040 USD a Gold v2 question against
0.0071 with thinking, same answer time as with the plan). Every round is streamed: the answer's text reaches the user as it is written.
A round that may still call the tool holds back its first HOLD_CHARS characters: text the model writes before a tool call ("Let me compute...") is
dropped, not shown. A longer text is passed on and stays on screen even if a tool call follows; the final event carries the whole checked answer.
"""
import datetime
import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.core.logging import logger
from app.modules.generation.answer_check.calculations import evaluate
from app.modules.generation.llm_client import chat_completion

MAX_TOOL_ROUNDS = 4
HOLD_CHARS = 200
MAX_TOKENS = 4096  # no reasoning to pay for; a Gold v2 answer is about 700 tokens (a cut reply is asked again with twice the budget)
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

# Conservative two-layer gate for round-1 tool_choice: default is "required" so no calculation is skipped (VT-12: 23/39 skipped under "auto").
# Relax to auto (None) ONLY when the question has a clear qualitative form (EN/VI) AND zero numeric/metric/comparison/change cues.
_CALC_VETO = re.compile(
    r"(?:"
    r"\b(?:how\s+(?:much|many)|amount|total|sum|net|gross|average|avg|mean|median|per\s+\w+|percent\w*|%|ratio|margin|times|multiple|intens\w*|"
    r"fcf|free\s+cash|ebitda|ebit|roic|roa|roe|eps|turnover|days|conversion|working\s+capital|coverage|leverage|payout|yield|tax\s+rate|rate|"
    r"capex|capital\s+expenditure|revenue|sales|income|earnings|profit|loss|cash\s+flow|cash|debt|borrow\w*|notes?\s+payable|assets?|liabilit\w*|equity|inventor\w*|"
    r"receivable|payable|expense|cost|backlog|repurchase|buyback|dividends?|price|shares?|stock\s+price|usd|eur|gbp|cad|vnd|dollars?|millions?|billions?|thousands?|"
    r"proceeds|gain|charge|reserve|obligation|maturit\w*|payment|benefit|sensitivity|concentrat\w*|"
    r"compare|versus|vs\.?|higher|lower|more|less|rank|highest|lowest|largest|smallest|most|least|biggest|best|worst|exceed|"
    r"change|grow\w*|increas\w*|decreas\w*|drop\w*|rise|rose|fall|fell|improv\w*|declin\w*|differ\w*|spread|gap|yoy|cagr|bps|basis\s+point|point|number\s+of|count|"
    r"consistent|fluctuat\w*|var\b|votes?|majority|proportion\w*|forecast\w*)\b"
    r"|(?:bao\s+nhiêu|số\s+tiền|tổng|trung\s+bình|tỷ\s+lệ|tỷ\s+số|tỷ\s+trọng|phần\s+trăm|biên|lần|bội\s+số|thâm\s+dụng|"
    r"doanh\s+thu|lợi\s+nhuận|lỗ|dòng\s+tiền|tiền\s+mặt|nợ|tài\s+sản|vốn\s+chủ|chi\s+phí|giá\s+vốn|cổ\s+tức|thuế\s+suất|giá\s+cổ\s+phiếu|cổ\s+phiếu|"
    r"so\s+sánh|cao\s+hơn|thấp\s+hơn|lớn\s+hơn|nhỏ\s+hơn|xếp\s+hạng|nhất|thay\s+đổi|tăng|giảm|chênh\s+lệch|cải\s+thiện|triệu|tỷ|nghìn|số\s+lượng|biến\s+động)"
    r")",
    re.I,
)
_QUAL_FORM = re.compile(
    r"(?:"
    r"^\s*(?:who|where|name|list|describe|explain|summarize|outline|identify)\b"
    r"|^\s*(?:when\s+(?:did|was|were|will)|on\s+what\s+date)\b"
    r"|^\s*(?:is|are|was|were|has|have|does|do|did)\b"
    r"|^\s*(?:what|which)\s+(?:industry|sector|business|products?|services?|geograph\w*|markets?|segments?|risks?|polic\w*|accounting|auditor|independent\s+registered|firm|events?|outcome|are\s+the\s+(?:primary|main|major|key|three))\b"
    r"|^\s*(?:as\s+of|in\s+their|at\s+the)\b[^?]*,\s*(?:is|are|has|have|does|do|did|what|who|where|how\s+did)\b"
    r"|^\s*(?:ai|ở\s+đâu|kể\s+tên|liệt\s+kê|mô\s+tả|giải\s+thích|tóm\s+tắt|khi\s+nào|vào\s+ngày\s+nào)\b"
    r"|(?:có\s+.+\s+không\b)"
    r")",
    re.I,
)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PLAIN_NUM = re.compile(r"^(?P<neg>[-−])?\s*[$€£¥]?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)?$")
_PAREN_NUM = re.compile(r"^\(\s*[$€£¥]?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<pct>%)?\s*\)$")


def first_tool_choice(question: str) -> Optional[str]:
    """"required" for every question that may need arithmetic or ranking; None (API auto) only for clearly qualitative questions."""
    if not question or _CALC_VETO.search(question):
        return "required"
    return None if _QUAL_FORM.search(question) else "required"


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


class _Held:
    """The listener of one round: passes text on once more than HOLD_CHARS arrived (or the round ends without a tool call)."""

    def __init__(self, send: Optional[Callable[[str], None]], hold: bool):
        self.send, self.buffer, self.open = send, "", not hold

    def __call__(self, piece: str) -> None:
        if self.send is None:
            return
        if self.open:
            self.send(piece)
            return
        self.buffer += piece
        if len(self.buffer) > HOLD_CHARS:
            self.open = True
            self.send(self.buffer)

    def finish(self, called_tool: bool) -> None:
        if self.send is not None and not self.open and self.buffer and not called_tool:
            self.send(self.buffer)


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


async def answer(messages: List[Dict[str, Any]], *, purpose: str, max_tokens: int = MAX_TOKENS,
                 on_delta: Optional[Callable[[str], None]] = None, first_tool_choice: Optional[str] = "required") -> str:
    """The answer written with the tools. Each API round is one call record (purpose as given); raises what chat_completion raises."""
    msgs = list(messages)
    for rounds in range(MAX_TOOL_ROUNDS + 1):
        offer = rounds < MAX_TOOL_ROUNDS
        listener = _Held(on_delta, hold=offer)
        # every round sends the same tools (the round that may not call one says "none"), so every round's prompt starts the same way
        msg = await chat_completion(msgs, max_tokens=max_tokens, thinking=False, purpose=purpose, tools=TOOLS,
                                    tool_choice=(first_tool_choice if rounds == 0 else None) if offer else "none", stream=True, on_delta=listener)
        if isinstance(msg, str):
            msg = {"content": msg, "tool_calls": []}
        listener.finish(bool(msg["tool_calls"]))
        if not msg["tool_calls"]:
            return msg["content"]
        msgs.append({"role": "assistant", "content": msg["content"], "tool_calls": msg["tool_calls"]})
        for call in msg["tool_calls"]:
            fn = call.get("function") or {}
            name = fn.get("name") or "calculate"
            result = dispatch_tool(name, fn.get("arguments") or "")
            if "error" in result:
                logger.info(f"{name}: arguments could not be evaluated")
            msgs.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)})
    return ""  # not reached: the last round may not call the tool
