"""Answer mode "tool" (settings.ANSWER_MODE, VT-12 08/12/2026): the answer call with thinking off and a `calculate` tool, so the arithmetic the model
cannot do without thinking (VT-01: 5 of 18 errors were wrong divisions) is done by code (generation/tool_func.py). The tool evaluates with answer_check/calculations.evaluate:
numbers, + - * /, brackets and percents through Python's own parser, nothing the model writes is ever executed.

The first round must call the tool (tool_choice "required": without it the model skipped the tool on 23 of 39 questions and wrote its own sums);
at most MAX_TOOL_ROUNDS rounds may call it, then the model writes in a conversation that never had tools (`_closing`). A hidden plan
before the tool (VT-12f) fixed a few ambiguous questions but cost one more round, which came too soon for the API's cache: the owner chose this version without it (08/12, 0.0040 USD a Gold v2 question against
0.0071 with thinking, same answer time as with the plan). Every round is streamed: the answer's text reaches the user as it is written.
A round that may still call the tool holds back its first HOLD_CHARS characters: text the model writes before a tool call ("Let me compute...") is
dropped, not shown. A longer text is passed on and stays on screen even if a tool call follows; the final event carries the whole checked answer.
"""
import json
import re
from typing import Any, Callable, Dict, List, Optional

from app.core.config import settings
from app.core.error_codes import Code
from app.core.logging import logger
from app.modules.generation.calc_form import FORM_TOOL, gap, run_form
from app.modules.generation.llm_client import LLMUnavailableError, chat_completion
from app.modules.generation.tool_func import COMPARE_TOOL, TOOLS, dispatch_tool

MAX_TOOL_ROUNDS = 7  # the longest natural chain seen takes 5 or 6 (a cash conversion cycle, VT-13); 348 of the 350 measured answers needed 3 or fewer
TOOL_MARKUP = "｜DSML｜"  # DeepSeek's own tool-call syntax: in a reply's text it is a call the API did not read, never an answer
HOLD_CHARS = 200
MAX_TOKENS = 4096  # no reasoning to pay for; a Gold v2 answer is about 700 tokens (a cut reply is asked again with twice the budget)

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


def first_tool_choice(question: str) -> Optional[str]:
    """"required" for every question that may need arithmetic or ranking; None (API auto) only for clearly qualitative questions."""
    if not question or _CALC_VETO.search(question):
        return "required"
    return None if _QUAL_FORM.search(question) else "required"


class _Held:
    """The listener of one round: passes text on once more than HOLD_CHARS arrived (or the round ends without a tool call)."""

    def __init__(self, send: Optional[Callable[[str], None]]):
        self.send, self.buffer, self.open = send, "", False

    def __call__(self, piece: str) -> None:
        if self.send is None:
            return
        self.buffer += piece
        if TOOL_MARKUP in self.buffer:  # a tool call written as text: nothing more of this round is shown
            return
        if self.open:
            self.send(piece)
        elif len(self.buffer) > HOLD_CHARS:
            self.open = True
            self.send(self.buffer)

    def finish(self, is_answer: bool) -> None:
        if self.send is not None and not self.open and self.buffer and is_answer:
            self.send(self.buffer)


def _with_status(text: str, gaps: List[str]) -> str:
    """An answer that forgot its machine block (7 of 157) counted as complete, also when the form was told a figure is missing: then it is "partial"."""
    from app.modules.generation.generator import META_CLOSE, META_OPEN, tagged  # here, not at the top: generator imports this module
    if not gaps or not text or META_OPEN in tagged(text):
        return text
    return f'{text}\n{META_OPEN}{{"status": "partial"}}{META_CLOSE}'


def _closing(messages: List[Dict[str, Any]], system: Optional[str], results: List[str]) -> List[Dict[str, Any]]:
    """The question asked afresh, without tools, the results so far as plain text. Not tool_choice "none": the API then only stops reading tool calls,
    the model still writes them, as text (DeepSeek-V3 issue 1807; 2 of 350 answers on 13/12). Without tools and past calls there is nothing to continue."""
    done = "\n".join(f"- {r}" for r in dict.fromkeys(results)) or "- none"
    note = ("Calculations already done for this question:\n" + done + "\nWrite the final answer now from the excerpts and these values. "
            "If a figure the question needs is not in the excerpts, say so.")
    first = [dict(messages[0], content=system)] if system is not None else messages[:1]
    return [*first, *messages[1:], {"role": "user", "content": note}]


async def answer(messages: List[Dict[str, Any]], *, purpose: str, max_tokens: int = MAX_TOKENS, on_delta: Optional[Callable[[str], None]] = None,
                 first_tool_choice: Optional[str] = "required", closing_system: Optional[str] = None) -> str:
    """The answer written with the tools. Each API round is one call record (purpose as given); raises what chat_completion raises.
    `closing_system`: the system message without the tool lines, for the closing conversation."""
    msgs, results, gaps = list(messages), [], []
    source = "\n".join(str(m["content"]) for m in messages if m["role"] == "user")  # the excerpts: where `compare` looks up a scale the model left out
    as_form = settings.CALC_FORM and settings.GENERATION_PROMPT == "v6"
    tools = [FORM_TOOL, COMPARE_TOOL] if as_form else TOOLS
    for rounds in range(MAX_TOOL_ROUNDS):
        listener = _Held(on_delta)
        msg = await chat_completion(msgs, max_tokens=max_tokens, thinking=False, purpose=purpose, tools=tools,
                                    tool_choice=first_tool_choice if rounds == 0 else None, stream=True, on_delta=listener)
        if isinstance(msg, str):
            msg = {"content": msg, "tool_calls": []}
        leaked = TOOL_MARKUP in msg["content"]
        listener.finish(not msg["tool_calls"] and not leaked)
        if not msg["tool_calls"]:
            if leaked:
                break
            return _with_status(msg["content"], gaps)
        msgs.append({"role": "assistant", "content": msg["content"], "tool_calls": msg["tool_calls"]})
        for call in msg["tool_calls"]:
            fn = call.get("function") or {}
            name, arguments = fn.get("name") or "calculate", fn.get("arguments") or ""
            form = as_form and name == "calculate"
            result, filled = run_form(arguments, source) if form else (dispatch_tool(name, arguments, source), None)
            if form and gap(result):
                gaps.append(gap(result))
            if "error" in result:
                logger.info(f"{name}: arguments could not be evaluated")
            else:
                results.append(f"{filled or json.loads(arguments)['expression']} = {result['value']}" if name == "calculate" else f"{name}: {json.dumps(result, ensure_ascii=False)}")
            msgs.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)})
    logger.info(f"tool rounds over after {len(results)} results: the answer is written without tools")
    listener = _Held(on_delta)
    text = await chat_completion(_closing(messages, closing_system, results + gaps), max_tokens=max_tokens, thinking=False, purpose=purpose, stream=True, on_delta=listener)
    if TOOL_MARKUP in text:
        raise LLMUnavailableError(Code.LLM_UNAVAILABLE)  # the user gets "try again", never the markup
    listener.finish(True)
    return _with_status(text, gaps)
