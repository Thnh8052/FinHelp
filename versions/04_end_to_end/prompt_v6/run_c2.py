"""The calculator as a form (C2) against today's calculator, prompt v6, DeepSeek (RULE_C2_DEEPSEEK.md, written before the run). One change: the tool.

  python run_c2.py <main folder> dry                     calls and cost, 0 calls
  python run_c2.py <main folder> live --max-usd 0.8      PAID, resumable
"""
import argparse
import asyncio
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path

import run_v6 as v

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "c2"
OFF, ON = "v6_now", "v6_form"
BLOCK = 20  # questions written by one side before the other side's turn: the switch is one setting for the whole process
_form = v.calculator.run_form


def _traced(arguments):
    reply, filled = _form(arguments)
    if v._TRACE.get() is not None:
        v._TRACE.get().append({"name": "calculate", "arguments": arguments, "result": reply, "filled": filled})
    return reply, filled


v.calculator.run_form = _traced


def tools(arm):
    return [v.calculator.FORM_TOOL, v.calculator.COMPARE_TOOL] if arm == ON else v.calculator.TOOLS


def called_calculate():
    """The questions that need the calculator: the official DeepSeek answer called a tool (more than one round; which tool was not kept) and Haiku's called `calculate`."""
    rounds = {r["id"] for f in v.OFFICIAL.values() for r in v._lines(f / "answers.jsonl") if (r.get("attempts") or 0) > 1}
    names = json.loads((HERE / "haiku" / "key_full2.json").read_text(encoding="utf-8"))
    return {x["id"] for e, x in names.items() if x["id"] in rounds and '"calculate"' in _text(HERE / "haiku" / "answers" / "full2" / f"{e}.tools.jsonl")}


def _text(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def hard():
    """The 12 questions with a figure taken out, as build_c2base.py wrote them (haiku/items/c2base)."""
    out = []
    for n, x in json.loads((HERE / "haiku" / "key_c2base.json").read_text(encoding="utf-8")).items():
        text = (HERE / "haiku" / "items" / "c2base" / f"{n}.txt").read_text(encoding="utf-8")
        system, user = text.split("\n\n===== USER =====\n", 1)
        system = system.removeprefix("===== SYSTEM =====\n")
        assert system.count(v.generator.TOOL_LINES_V6) == 1 and x["question"] in user, n
        out.append({"id": f"{n}:{x['id']}", "set": "hard", "question": x["question"], "gold": x["gold"], "gone": x["gone"],
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "closing": system.replace(v.generator.TOOL_LINES_V6, "")})
    return out


def items(loaded):
    used = {x["id"].split(":", 1)[1] for x in hard()}
    calc, out = called_calculate(), hard()
    for s in ("fb", "gold"):
        pool = sorted((i for i in loaded if i["set"] == s and not v.fixed(i) and i["id"] in calc and i["id"] not in used), key=lambda i: i["id"])
        for i in sorted(random.Random(88).sample(pool, 44), key=lambda i: i["id"]):
            msgs, closing, _ = v.sent(i, "v6")
            out.append({"id": i["id"], "set": s, "question": i["question"], "gold": i["gold"]["answer"], "messages": msgs, "closing": closing, "req": i["req"]["v6"]})
    return out


def key(item, arm):
    return hashlib.sha256(json.dumps([v.settings.DEFAULT_LLM_MODEL, item["messages"], item["closing"], tools(arm)], ensure_ascii=False).encode("utf-8")).hexdigest()


def load(arm):
    return {r["id"]: r for r in v._lines(RESULTS / f"{arm}.jsonl") if r.get("answer_raw") is not None}


def todo(rows, arm):
    done = load(arm)
    return [r for r in rows if done.get(r["id"], {}).get("key") != key(r, arm)]


async def ask(item, arm):
    """One answer; what was paid for is in the record whatever goes wrong."""
    calls, trace, raw, error, t0 = [], [], None, None, v.time.perf_counter()
    t1, t2 = v.llm_client.REQUEST_CALLS.set(calls), v._TRACE.set(trace)
    try:
        raw = await v.calculator.answer(item["messages"], purpose="answer", first_tool_choice=v.calculator.first_tool_choice(item["question"]), closing_system=item["closing"])
    except Exception as exc:
        error = f"{type(exc).__name__}: {getattr(exc, 'code', '') or exc}"[:300]
    finally:
        v.llm_client.REQUEST_CALLS.reset(t1)
        v._TRACE.reset(t2)
    usage = {k: sum(c.get(k, 0) for c in calls) for k in v.llm_client.TOKEN_KEYS}
    rec = {"id": item["id"], "set": item["set"], "arm": arm, "key": key(item, arm), "question": item["question"], "answer_raw": raw, "error": error, "tool_trace": trace,
           "calls": len(calls), "usage": usage, "cost_usd": v.e2e.cost_usd(usage), "seconds": round(v.time.perf_counter() - t0, 2), "written_at": v.time.strftime("%Y-%m-%dT%H:%M:%S")}
    if raw and "req" in item:
        rec.update(v.finish(raw, item["req"]))
    return rec


async def live(rows, max_usd, concurrency=8):
    RESULTS.mkdir(parents=True, exist_ok=True)
    spent, failed, sem = 0.0, 0, asyncio.Semaphore(concurrency)
    v.settings.GENERATION_PROMPT = "v6"

    async def one(item, arm):
        nonlocal spent, failed
        async with sem:
            if spent >= max_usd or failed >= 5:
                return
            rec = await ask(item, arm)
            spent += rec["cost_usd"]
            failed = failed + 1 if rec["error"] else 0
            with open(RESULTS / f"{arm}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    for n in range(0, len(rows), BLOCK):
        for arm in ((OFF, ON) if n // BLOCK % 2 == 0 else (ON, OFF)):
            v.settings.CALC_FORM = arm == ON
            await asyncio.gather(*(one(r, arm) for r in todo(rows[n:n + BLOCK], arm)))
    print(f"spent {spent:.4f} USD of {max_usd} | left {sum(len(todo(rows, a)) for a in (OFF, ON))} | failures in a row {failed}")


def dry(rows):
    tok = statistics.mean(v.e2e._prompt_tokens(r["messages"]) for r in rows)
    pilot = v._lines(v.RESULTS / "run1" / "v6" / "answers.jsonl")
    cost, calls = statistics.mean(r["cost_usd"] for r in pilot), statistics.mean(len(r["calls"]) for r in pilot)
    print(f"questions {len(rows)}: { {s: sum(r['set'] == s for r in rows) for s in ('hard', 'fb', 'gold')} } | input tokens a round {tok:.0f} | left to write {sum(len(todo(rows, a)) for a in (OFF, ON))}")
    print(f"pilot of prompt v6: {cost:.5f} USD and {calls:.2f} calls an answer -> {2 * len(rows)} answers, about {2 * len(rows) * calls:.0f} calls, about {2 * len(rows) * cost:.2f} USD")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("data_root")
    ap.add_argument("mode", choices=("dry", "live"))
    ap.add_argument("--max-usd", type=float, default=0.0)
    args = ap.parse_args()
    if args.mode == "live" and args.max_usd <= 0:
        sys.exit("--max-usd is needed: this mode is paid")
    chosen = random.Random(5).sample(got := items(v.load_items()), len(got))  # mixed, so that every block holds all three sets
    dry(chosen) if args.mode == "dry" else asyncio.run(live(chosen, args.max_usd))
