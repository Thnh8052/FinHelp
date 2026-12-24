"""C2: the `calculate` tool as a form (settings.CALC_FORM, with prompt v6). The model lists every figure by name with the value the
documents print, or "missing", then writes the formula with those names; code puts the values in and computes. Asked for a figure by its name, the model says that
it is missing; with a bare expression it put another printed line item in its place (21/12, DeepSeek with an earlier prompt, 12 questions whose page was taken
out, 3 runs each: 13 good answers of 36 without the form, 35 with it; 23/12, prompt v6, one run: 5 of 12 and 10 of 12). The code cannot tell whether a listed value is the right line item."""
import ast
import json
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from app.modules.generation.tool_func import _VALUE_SCALE, _fmt_num, _parse_compare_value

FORM_TOOL = {"type": "function", "function": {
    "name": "calculate",
    "description": "Evaluate one formula and return its value. First list every figure the formula needs in `inputs`, one entry per figure, copied as printed. Then "
                   "write `expression` with those names only. Operators: + - * / ** and brackets; plain constants such as 100, 365 or 2 are allowed. A percent such as "
                   "12.5% is read as 0.125. Call it once for each result you will state. Arithmetic only: use `compare` to rank values, pick the "
                   "highest/lowest, or order dates. Example when a figure is not given: inputs [{\"name\": \"total_debt_FY2031_USDm\", \"value\": \"1,400\"}, "
                   "{\"name\": \"total_assets_FY2031_USDm\", \"value\": \"missing\"}], expression \"total_debt_FY2031_USDm / total_assets_FY2031_USDm\".",
    "parameters": {"type": "object", "properties": {
        "inputs": {"type": "array", "minItems": 1, "items": {"type": "object", "properties": {
            "name": {"type": "string", "description": "Line item, period and unit, joined by underscores, e.g. total_debt_FY2031_USDm; add the company when there are several"},
            "value": {"type": "string", "description": "The figure as printed, e.g. '1,400', '(312)' or '12.5%'. Write 'missing' when neither the excerpts nor the user "
                                                       "gives it; never fill in a guess or another line item."}},
            "required": ["name", "value"]}},
        "expression": {"type": "string", "description": "E.g. total_debt_FY2031_USDm / total_assets_FY2031_USDm * 100"}},
        "required": ["inputs", "expression"]}}}

# asked for a year that is not over, the model wrote "missing" and stopped, with nine months printed for both years (21/12, approved by the owner)
SHORTER = " If the documents print the same measure for a shorter period in both years, calculate that and state its length."
# "tell the user which figure is missing" made the answer say it again and again: 12 of 27 answers against 6 (prompt_v6/RULE_LOI_DAN.md)
ONCE = "explain this gap once, in the opening sentence; in the conclusion, only say in a few words what it leaves open."
MAX_EXPRESSION = 2000
_SCALE_NAME = re.compile(r"_(USD|EUR|GBP|JPY|CNY|RMB|VND|CAD|AUD|CHF|KRW|INR|HKD|SGD)?_?(?:(thousands?|k|nghìn)|(millions?|mn|mm|m|triệu)|(billions?|bn|b|tỷ)|(trillions?|tn))$", re.I)
_SHIFT = {Decimal(1000): 3, Decimal(1000000): 6, Decimal(1000000000): 9}
_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b}


def _value(node: ast.AST, values: Dict[str, Decimal]) -> Decimal:
    """The formula computed from its parts: + - * /, a sign, numbers and the listed names; anything else is an error."""
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_value(node.left, values), _value(node.right, values))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):  # a yearly growth rate: (new / old) ** (1 / 3) - 1
        base, power = _value(node.left, values), _value(node.right, values)
        if base <= 0 or abs(power) > 50:
            raise ValueError("power")
        return base ** power
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _value(node.operand, values) * (-1 if isinstance(node.op, ast.USub) else 1)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Decimal(str(node.value))
    if isinstance(node, ast.Name) and node.id in values:
        return values[node.id]
    raise ValueError(ast.unparse(node)[:60])


class MixedScales(Exception):
    """Two figures whose names give different scales (USDbn, USDm) were put together."""


def _scale(node: ast.AST, names: Dict[str, str]) -> Optional[Tuple[int, bool]]:
    """(power of ten of the figure's scale, whether it is money), read from the names, None when they do not say. `* 1000` and `/ 1000` change it."""
    if isinstance(node, ast.UnaryOp):
        return _scale(node.operand, names)
    if isinstance(node, ast.Name):
        m = _SCALE_NAME.search(names.get(node.id, ""))
        return (3 * next(i for i in range(1, 5) if m[i + 1]), bool(m[1])) if m else None
    if not isinstance(node, ast.BinOp):
        return None
    left, right = _scale(node.left, names), _scale(node.right, names)
    if isinstance(node.op, (ast.Mult, ast.Div)):
        by = _SHIFT.get(Decimal(str(node.right.value))) if isinstance(node.right, ast.Constant) else None
        if left and by:
            return left[0] - by if isinstance(node.op, ast.Mult) else left[0] + by, left[1]
        if left and right and isinstance(node.op, ast.Div) and left[1] and right[1] and left[0] != right[0]:
            raise MixedScales
        if left and right or isinstance(node.op, ast.Div) and right:
            return None
        return left or right
    if isinstance(node.op, (ast.Add, ast.Sub)):
        if left and right and left[0] != right[0]:
            raise MixedScales
        return left or right
    return None


def gap(reply: Dict[str, Any]) -> str:
    """The figures a reply says are missing ("cogs_FY2019 is missing from the documents"), or ""."""
    m = re.match(r"(?:not calculated: )?(.+? (?:is|are) missing from the documents)", reply.get("error") or reply.get("note") or "")
    return m[1] if m else ""


def run_form(arguments: str, source: str = "") -> Tuple[Dict[str, Any], Optional[str]]:
    """(the reply to the model: {"value"} or {"error"}, the formula with its printed figures filled in, or None after an error).
    `source`: the excerpts, where "1.234" is looked up (one thousand in a Vietnamese report)."""
    try:
        call = json.loads(arguments)
        inputs, expression = call.get("inputs"), call.get("expression")
    except (ValueError, AttributeError):
        inputs = expression = None
    if not (isinstance(inputs, list) and inputs and all(isinstance(i, dict) for i in inputs) and isinstance(expression, str) and expression.strip()):
        return {"error": "cannot evaluate: list every figure in `inputs` (name and value), then write `expression` with those names"}, None
    printed: Dict[str, str] = {}
    values: Dict[str, Decimal] = {}
    missing: List[str] = []
    for item in inputs:
        name, raw = str(item.get("name") or "").strip(), item.get("value")
        shown = raw.strip() if isinstance(raw, str) else raw
        if not name or name in printed:
            return {"error": f"cannot evaluate: {name} is listed twice; give each figure its own name" if name else "cannot evaluate: every input needs a name"}, None
        printed[name] = str(shown)
        if isinstance(shown, str) and shown.lower() == "missing":
            missing.append(name)
            continue
        if isinstance(shown, str) and _VALUE_SCALE.match(shown):
            return {"error": f"cannot evaluate: {name} is written with its scale; write all values as plain numbers in one scale and put the unit in the name"}, None
        if isinstance(shown, str) and re.fullmatch(r"[-–—−]+", shown):  # nil in a report, "no figure" in our own tables: only the model knows which
            return {"error": f"cannot evaluate: the value of {name} is a dash; write '0' if the document prints a dash for nil, or 'missing' if it gives no figure"}, None
        got = _parse_compare_value(shown, source)
        if got is None or got[0] == "date":
            return {"error": f"cannot evaluate: the value of {name} must be one figure as printed, or 'missing'"}, None
        values[name] = Decimal(str(got[1])) / (100 if got[0] == "pct" else 1)
    names = list(printed)
    listed = re.compile(rf"(?<!\w)(?:{'|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))})(?!\w)")
    said = f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing from the documents"
    if set(missing) & set(listed.findall(expression)):
        return {"error": f"not calculated: {said}. Calculate the parts whose figures are given. In the answer, " + ONCE + SHORTER}, None
    text = listed.sub(lambda m: f"v{names.index(m.group())}_", expression)
    unlisted = [w for w in dict.fromkeys(re.findall(r"[^\W\d]\w*", re.sub(r"\bv\d+_(?!\w)", " ", text)))]
    if unlisted and re.fullmatch(r"[\w\s.,+\-*/^()×÷−]*", text) and "__" not in text and "." not in re.sub(r"\d\.\d", "", text):
        return {"error": f"cannot evaluate: {', '.join(unlisted)} is used in the expression but not listed in `inputs`"}, None
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text).replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**").strip()
    try:
        if len(expression) > MAX_EXPRESSION:
            raise ValueError
        tree = ast.parse(text, mode="eval").body
        _scale(tree, {f"v{i}_": n for i, n in enumerate(names)})
        value = _value(tree, {f"v{i}_": values[n] for i, n in enumerate(names) if n in values})
    except MixedScales:
        return {"error": "cannot evaluate: the names give different scales (such as USDbn and USDm); convert one inside the expression, e.g. cash_USDbn * 1000"}, None
    except (SyntaxError, ValueError, ArithmeticError, RecursionError, MemoryError):
        return {"error": "cannot evaluate: only the listed names and numbers with + - * / ** and brackets; no division by zero"}, None
    reply: Dict[str, Any] = {"value": _fmt_num(float(value))}
    if missing:  # listed, not used by this formula: the result stands, the gap is still said
        reply["note"] = f"{said}: in the answer, " + ONCE + SHORTER
    return reply, listed.sub(lambda m: printed[m.group()], expression)
