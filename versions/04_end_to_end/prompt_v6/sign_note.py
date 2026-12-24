"""Trial, not in the backend: what the C2 calculator would say when a formula subtracts a figure printed as a negative (RULE_DAU_NGOAC.md).
  python sign_note.py     which of the stored calls of the 350-question run would get the note, 0 calls"""
import ast
import json
import re
import sys
from pathlib import Path

NEGATIVE = re.compile(r"\s*[$€£]?\s*(?:\(\s*[$€£]?\s*|[-–—−]\s*[$€£]?\s*)\d")
NOTE = ("Check the sign: {names}. Subtracting a negative figure adds it to the result. To take a cost or cash outflow away, call again with + in front of it. "
        "If adding it is what you meant, such as a tax benefit, keep this value. Do not mention this check in the answer.")


def subtracted(arguments):
    """[(name, printed value)]: figures printed as a negative that the formula subtracts. A change in one line item (sales_2022 - sales_2021) is left out."""
    call = json.loads(arguments)
    neg = {str(i["name"]).strip(): i["value"].strip() for i in call["inputs"] if isinstance(i.get("value"), str) and NEGATIVE.match(i["value"])}
    stem = lambda n: re.sub(r"\d+", "", n.id) if isinstance(n, ast.Name) else None
    found = []
    for node in ast.walk(ast.parse(call["expression"].strip().replace("−", "-").replace("^", "**"), mode="eval")):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Sub) and isinstance(node.right, ast.Name) and node.right.id in neg and stem(node.left) != stem(node.right):
            found.append((node.right.id, neg[node.right.id]))
    return found


def with_note(arguments, reply):
    if "value" not in reply:
        return reply
    try:
        found = subtracted(arguments)
    except (SyntaxError, ValueError, KeyError, TypeError):
        return reply
    return {**reply, "check": NOTE.format(names=", ".join(f"{n} is printed as {v}" for n, v in found))} if found else reply


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    n = 0
    for line in (Path(__file__).parent / "results/run2/v6/answers.jsonl").open(encoding="utf-8"):
        r = json.loads(line)
        for t in r["tool_trace"] or []:
            if t["name"] == "calculate":
                n += 1
                if (new := with_note(t["arguments"], t["result"])) != t["result"]:
                    print(r["id"], json.loads(t["arguments"])["expression"], new)
    print(n, "calls")
