"""Answer mode "tool" (settings.ANSWER_MODE, VT-12 08/12/2026): the answer call with thinking off and a `calculate` tool, so the arithmetic the model
cannot do without thinking (VT-01: 5 of 18 errors were wrong divisions) is done by code. The tool evaluates with answer_check/calculations.evaluate:
numbers, + - * /, brackets and percents through Python's own parser, nothing the model writes is ever executed.

The first round writes a short hidden plan and the first tool calls together (tool_choice "auto"; with "required" the model wrote no plan). A
first round that calls no tool but writes a calculation is dropped unseen and asked again with the tool required (without the plan and that
rule the model skipped the tool on 23 of 39 questions and wrote its own sums). At most MAX_TOOL_ROUNDS rounds may call it, then the model writes. Every round is streamed: the answer's text reaches the user as it is written.
A round that may still call the tool holds back its first HOLD_CHARS characters: text the model writes before a tool call ("Let me compute...") is
dropped, not shown. A longer text is passed on and stays on screen even if a tool call follows; the final event carries the whole checked answer.
"""
import json
from contextvars import ContextVar
from typing import Any, Callable, Dict, List, Optional

from app.core.logging import logger
from app.modules.generation.answer_check.calculations import evaluate, is_calc, steps
from app.modules.generation.llm_client import chat_completion

# A short hidden plan first (owner approved 08/12): the parts of the question, period mapping, definitions, what is compared, so the model works
# out what thinking would have before it computes and writes. Never shown, never in the answer. A round of its own cost one more API round: the
# next one came too soon for the API's cache and paid the whole context again (Gold v2: 0.0089 USD a question against 0.0071 with thinking).
PLAN_OPEN, PLAN_CLOSE = "<plan>", "</plan>"
PLANS: ContextVar = ContextVar("answer_plans", default=None)  # the request's plans (a list, set by the caller) for its trace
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
    return {"error": CANNOT} if got is None else {"value": round(got[0], 10)}


def split_plan(text: str) -> "tuple[str, str]":
    """(plan, rest) of a reply that opens with <plan>...</plan>; ("", text) for any other."""
    body = text.lstrip()
    if body.startswith(PLAN_OPEN) and PLAN_CLOSE in body:
        plan, rest = body[len(PLAN_OPEN):].split(PLAN_CLOSE, 1)
        return plan.strip(), rest.strip()
    return "", text.strip()


def _writes_a_calculation(text: str) -> bool:
    return any(is_calc(left) for left, _, _ in steps(text))


async def answer(messages: List[Dict[str, Any]], *, purpose: str, max_tokens: int = MAX_TOKENS,
                 on_delta: Optional[Callable[[str], None]] = None) -> str:
    """The answer written with the tool. Each API round is one call record (purpose as given); raises what chat_completion raises."""
    msgs = list(messages)
    forced = False
    for rounds in range(MAX_TOOL_ROUNDS + 1):
        first, offer = rounds == 0, rounds < MAX_TOOL_ROUNDS
        choice = ("auto" if first else "required" if forced else None) if offer else "none"
        forced = False
        listener = _Held(None if first else on_delta, hold=offer)  # the first round is held whole: it may be dropped
        msg = await chat_completion(msgs, max_tokens=max_tokens, thinking=False, purpose=purpose, tools=[TOOL], tool_choice=choice,
                                    stream=True, on_delta=listener)
        if isinstance(msg, str):
            msg = {"content": msg, "tool_calls": []}
        plan, text = split_plan(msg["content"])
        if plan and PLANS.get() is not None:
            PLANS.get().append(plan)
        listener.finish(bool(msg["tool_calls"]))
        if not msg["tool_calls"]:
            if first and _writes_a_calculation(text):  # a sum of its own: dropped, asked again with the tool required
                logger.info("calculate: the first reply computed without the tool; asked again")
                if plan:
                    msgs.append({"role": "assistant", "content": f"{PLAN_OPEN}{plan}{PLAN_CLOSE}"})
                forced = True
                continue
            if first and on_delta and text:
                on_delta(text)
            return text
        msgs.append({"role": "assistant", "content": msg["content"], "tool_calls": msg["tool_calls"]})
        for call in msg["tool_calls"]:
            result = run_tool((call.get("function") or {}).get("arguments") or "")
            if "error" in result:
                logger.info("calculate: an expression could not be evaluated")
            msgs.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result)})
    return ""  # not reached: the last round may not call the tool
