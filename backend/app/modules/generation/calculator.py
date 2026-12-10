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
import json
from typing import Any, Callable, Dict, List, Optional

from app.core.logging import logger
from app.modules.generation.answer_check.calculations import evaluate
from app.modules.generation.llm_client import chat_completion

MAX_TOOL_ROUNDS = 4
HOLD_CHARS = 200
MAX_TOKENS = 4096  # no reasoning to pay for; a Gold v2 answer is about 700 tokens (a cut reply is asked again with twice the budget)
CANNOT = "cannot evaluate: only numbers with + - * / and brackets; compare values or order dates yourself"
TOOL = {"type": "function", "function": {
    "name": "calculate",
    "description": "Evaluate one arithmetic expression and return its value. Numbers may have thousands commas (1,185). Operators: + - * / and "
                   "brackets. A percent such as 12.5% is read as 0.125. Only arithmetic: comparing values, picking the largest or "
                   "ordering dates is not arithmetic: do that yourself from the figures.",
    "parameters": {"type": "object", "properties": {"expression": {"type": "string", "description": "e.g. (1,185 + 454) / 1,513"}},
                   "required": ["expression"]}}}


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


async def answer(messages: List[Dict[str, Any]], *, purpose: str, max_tokens: int = MAX_TOKENS,
                 on_delta: Optional[Callable[[str], None]] = None) -> str:
    """The answer written with the tool. Each API round is one call record (purpose as given); raises what chat_completion raises."""
    msgs = list(messages)
    for rounds in range(MAX_TOOL_ROUNDS + 1):
        offer = rounds < MAX_TOOL_ROUNDS
        listener = _Held(on_delta, hold=offer)
        # every round sends the same tools (the round that may not call one says "none"), so every round's prompt starts the same way
        msg = await chat_completion(msgs, max_tokens=max_tokens, thinking=False, purpose=purpose, tools=[TOOL],
                                    tool_choice=("required" if rounds == 0 else None) if offer else "none", stream=True, on_delta=listener)
        if isinstance(msg, str):
            msg = {"content": msg, "tool_calls": []}
        listener.finish(bool(msg["tool_calls"]))
        if not msg["tool_calls"]:
            return msg["content"]
        msgs.append({"role": "assistant", "content": msg["content"], "tool_calls": msg["tool_calls"]})
        for call in msg["tool_calls"]:
            result = run_tool((call.get("function") or {}).get("arguments") or "")
            if "error" in result:
                logger.info("calculate: an expression could not be evaluated")
            msgs.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)})
    return ""  # not reached: the last round may not call the tool
