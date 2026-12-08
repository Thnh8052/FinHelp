"""Answer mode "tool" (settings.ANSWER_MODE, VT-12 08/12/2026): the answer call with thinking off and a `calculate` tool, so the arithmetic the model
cannot do without thinking (VT-01: 5 of 18 errors were wrong divisions) is done by code. The tool evaluates with answer_check/calculations.evaluate:
numbers, + - * /, brackets and percents through Python's own parser, nothing the model writes is ever executed.

The first round must call the tool (tool_choice "required": without it the model skipped the tool on 23 of 39 questions and wrote its own sums);
at most MAX_TOOL_ROUNDS rounds may call it, then the model has to write. Tool rounds are not streamed; the answer is passed on whole once written.
"""
import json
from typing import Any, Callable, Dict, List, Optional

from app.core.logging import logger
from app.modules.generation.answer_check.calculations import evaluate
from app.modules.generation.llm_client import chat_completion

MAX_TOOL_ROUNDS = 4
MAX_TOKENS = 4096  # no reasoning to pay for; a Gold v2 answer is about 700 tokens (a cut reply is asked again with twice the budget)
CANNOT = "cannot evaluate: only numbers with + - * / and brackets; compare values or order dates yourself"
TOOL = {"type": "function", "function": {
    "name": "calculate",
    "description": "Evaluate one arithmetic expression and return its value. Numbers may have thousands commas (1,185). Operators: + - * / and "
                   "brackets. A percent such as 12.5% is read as 0.125. Only arithmetic: comparing values, picking the largest or "
                   "ordering dates is not arithmetic: do that yourself from the figures.",
    "parameters": {"type": "object", "properties": {"expression": {"type": "string", "description": "e.g. (1,185 + 454) / 1,513"}},
                   "required": ["expression"]}}}


def run_tool(arguments: str) -> Dict[str, Any]:
    """The tool's reply to the model, from the JSON arguments it sent: {"value": number} or {"error": CANNOT}."""
    try:
        expression = json.loads(arguments).get("expression", "")
    except (ValueError, AttributeError):
        expression = ""
    got = evaluate(expression, fraction=True) if isinstance(expression, str) and expression else None
    return {"error": CANNOT} if got is None else {"value": round(got[0], 10)}


async def answer(messages: List[Dict[str, Any]], *, purpose: str, max_tokens: int = MAX_TOKENS,
                 on_delta: Optional[Callable[[str], None]] = None) -> str:
    """The answer written with the tool. Each API round is one call record (purpose as given); raises what chat_completion raises."""
    msgs = list(messages)
    for rounds in range(MAX_TOOL_ROUNDS + 1):
        offer = rounds < MAX_TOOL_ROUNDS
        msg = await chat_completion(msgs, max_tokens=max_tokens, thinking=False, purpose=purpose, tools=[TOOL] if offer else None,
                                    tool_choice="required" if rounds == 0 else None)
        if isinstance(msg, str):  # the last round has no tools: chat_completion returns the text
            msg = {"content": msg, "tool_calls": []}
        if not msg["tool_calls"]:
            if on_delta and msg["content"]:
                on_delta(msg["content"])
            return msg["content"]
        msgs.append({"role": "assistant", "content": msg["content"], "tool_calls": msg["tool_calls"]})
        for call in msg["tool_calls"]:
            result = run_tool((call.get("function") or {}).get("arguments") or "")
            if "error" in result:
                logger.info("calculate: an expression could not be evaluated")
            msgs.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)})
    return ""  # not reached: the last round offers no tool
