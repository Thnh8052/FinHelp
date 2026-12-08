"""VT-12: the answer call with thinking ON (production), OFF, and OFF + a `calculate` tool (DeepSeek function calling).

Rule written before the run (owner approved 08/12/2026): the tool arm gets at least 24/30 right (graded by hand against the FinanceBench answer,
same standard for all arms) and its median seconds are below the ON arm's. Reported too: tool rounds, results the model wrote without the tool.

Questions: 30 FinanceBench questions whose evidence pages are all in the 6 excerpts the production search returned in VT-03 (decomposer thinking off,
compl6 true), so a wrong answer is a writing error, not a search error: the first 24 'metrics-generated' by id, then the first 6 other questions that
start with a yes/no word. Context = those 6 chunks, built and prompted by production code (SYSTEM_V5, build_context, build_messages).
Backend code: the feat/latency-step1 worktree (kept-alive client). Arms are interleaved per question (API load drifts).

  --limit N : only the first N questions (dry run)
  --set hard: (owner approved 08/12) every other compl6 question that is 'metrics-generated' (after the first 24) or 'novel-generated', arms ON and
              TOOL only, written to results/answers_hard.json. Rule written before the run: TOOL loses at most 3 questions net against ON (every
              loss read) and its median seconds stay below ON's.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parent.parent
REPO = VERSIONS_DIR.parent
WORKTREE_BACKEND = REPO / ".claude" / "worktrees" / "agent-a03997b10699d327f" / "backend"
sys.path.insert(0, str(VERSIONS_DIR))

from _shared.datasets import load_audit_chunks, load_fb150  # noqa: E402
from _shared.generate_llm_snapshots import usd_peak  # noqa: E402

RES = HERE / "results"
VT03_ROWS = VERSIONS_DIR / "05_latency" / "vt03_decomposer_thinking" / "results" / "per_question_off.jsonl"
ARMS = ("on", "off", "tool")
MAX_TOOL_ROUNDS = 4
YES_NO = re.compile(r"^(is|are|was|were|does|do|did|has|have|can|will)\b", re.I)

TOOL_PROMPT = """

Calculations
- For every arithmetic step, call the `calculate` tool with the expression (numbers as printed in the excerpts, + - * / and brackets)
  and use the value it returns. Never compute a result yourself.
- Do all calculations before you write the answer, because the answer opens with the result."""

TOOL = {"type": "function", "function": {
    "name": "calculate",
    "description": "Evaluate one arithmetic expression and return its value. Numbers may have thousands commas (1,185). Operators: + - * / and "
                   "brackets. A percent such as 12.5% is read as 0.125. Only arithmetic: comparing values, picking the largest or "
                   "ordering dates is not arithmetic: do that yourself from the figures.",
    "parameters": {"type": "object", "properties": {"expression": {"type": "string", "description": "e.g. (1,185 + 454) / 1,513"}},
                   "required": ["expression"]}}}


def select_questions(which: str = "easy"):
    gold = {g["financebench_id"]: g for g in load_fb150()}
    rows = sorted((json.loads(line) for line in VT03_ROWS.open(encoding="utf-8")), key=lambda r: r["id"])
    ok = [r for r in rows if r["compl6"]]
    calc = [r for r in ok if r["question_type"] == "metrics-generated"][:24]
    yn = [r for r in ok if r["question_type"] != "metrics-generated" and YES_NO.match(gold[r["id"]]["question"].strip())][:6]
    if which == "hard":
        used = {r["id"] for r in calc + yn}
        rest = [r for r in ok if r["id"] not in used and r["question_type"] in ("metrics-generated", "novel-generated")]
        return [(r, gold[r["id"]]) for r in rest]
    return [(r, gold[r["id"]]) for r in calc + yn]


def context_chunks(row, by_id):
    out = []
    for cid in row["top_chunk_ids"]:
        c = by_id[cid]
        out.append({"document_id": c["doc_id"], "document_label": c["doc_id"].replace("_", " "), "page": c["page_num"], "content": c["text"]})
    return out


def setup_backend():
    os.chdir(REPO / "backend")  # settings read backend/.env (the API key, never printed)
    sys.path.insert(0, str(WORKTREE_BACKEND))
    from app.core.config import settings
    from app.modules.generation import generator, llm_client
    from app.modules.generation.answer_check import calculations
    assert settings.GENERATION_PROMPT == "v5", settings.GENERATION_PROMPT
    return settings, generator, llm_client, calculations


def calc_value(calculations, expression: str):
    got = calculations.evaluate(expression, fraction=True)
    return {"error": "cannot evaluate: only numbers with + - * / and brackets; compare values or order dates yourself"} if got is None else {"value": round(got[0], 10)}


async def tool_arm(settings, llm_client, calculations, messages):
    """Function-calling loop: up to MAX_TOOL_ROUNDS rounds with the tool, then one call without it. Non-streamed (the total time is what is compared)."""
    msgs = [dict(messages[0], content=messages[0]["content"] + TOOL_PROMPT), messages[1]]
    headers = {"Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}", "Content-Type": "application/json"}
    url = f"{settings.LLM_BASE_URL}/chat/completions"
    client = llm_client._client()
    calls, rounds = [], 0
    while True:
        payload = {"model": settings.DEFAULT_LLM_MODEL, "temperature": 0.0, "max_tokens": 1500, "thinking": {"type": "disabled"}, "messages": msgs}
        if rounds < MAX_TOOL_ROUNDS:
            payload["tools"] = [TOOL]
        resp = await client.post(url, headers=headers, json=payload, timeout=120)
        resp.raise_for_status()
        body = resp.json()
        llm_client._record_usage(body.get("usage"))
        msg = body["choices"][0]["message"]
        tcs = msg.get("tool_calls") or []
        if not tcs:
            return msg.get("content") or "", calls, rounds, body["choices"][0].get("finish_reason")
        rounds += 1
        msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcs})
        for tc in tcs:
            try:
                expr = json.loads(tc["function"]["arguments"]).get("expression", "")
            except (ValueError, AttributeError):
                expr = ""
            result = calc_value(calculations, expr)
            calls.append({"round": rounds, "expression": expr, **result})
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": json.dumps(result)})


async def one(arm, settings, generator, llm_client, calculations, question, chunks):
    messages = generator.build_messages(generator.build_context(chunks), question)
    usage = Counter()
    tok = llm_client.REQUEST_USAGE.set(usage)
    t0 = time.perf_counter()
    extra = {}
    try:
        if arm == "tool":
            answer, calls, rounds, finish = await tool_arm(settings, llm_client, calculations, messages)
            extra = {"tool_calls": calls, "rounds": rounds, "finish_reason": finish}
        else:
            answer = await llm_client.chat_completion(messages, max_tokens=1500, stream=True, thinking=(arm == "on"), purpose="answer")
    finally:
        llm_client.REQUEST_USAGE.reset(tok)
    return {"answer": answer, "sec": round(time.perf_counter() - t0, 2), "usage": dict(usage), "usd_peak": round(usd_peak(usage), 6), **extra}


async def main_async(limit: int, which: str):
    arms = ARMS if which == "easy" else ("on", "tool")
    out_file = RES / ("answers.json" if which == "easy" else "answers_hard.json")
    picked = select_questions(which)[:limit]
    settings, generator, llm_client, calculations = setup_backend()
    by_id = {c["chunk_id"]: c for c in load_audit_chunks("st1024_chandra", "eval_84")}
    RES.mkdir(parents=True, exist_ok=True)
    out = []
    for i, (row, g) in enumerate(picked):
        chunks = context_chunks(row, by_id)
        item = {"id": row["id"], "question_type": row["question_type"], "question": g["question"], "gold_answer": g["answer"],
                "ev_pages": row["ev_pages"]}
        order = arms[i % len(arms):] + arms[:i % len(arms)]  # rotate which arm goes first
        for arm in order:
            item[arm] = await one(arm, settings, generator, llm_client, calculations, g["question"], chunks)
        out.append(item)
        out_file.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"  {i + 1}/{len(picked)} {row['id']} " + " ".join(f"{a} {item[a]['sec']}s" for a in arms)
              + f" | tool rounds {item['tool']['rounds']} calls {len(item['tool']['tool_calls'])}", flush=True)
    await llm_client.close()
    for arm in arms:
        secs = sorted(x[arm]["sec"] for x in out)
        comp = [x[arm]["usage"].get("completion_tokens", 0) for x in out]
        print(f"{arm}: n {len(out)} | sec median {statistics.median(secs):.2f} p90 {secs[int(0.9 * (len(secs) - 1))]:.2f} max {secs[-1]:.2f} | "
              f"completion mean {statistics.mean(comp):.0f} | usd {sum(x[arm]['usd_peak'] for x in out):.4f}")
    rounds = Counter(x["tool"]["rounds"] for x in out)
    print(f"tool rounds per question: {dict(sorted(rounds.items()))} | expressions that failed: "
          f"{sum(1 for x in out for c in x['tool']['tool_calls'] if 'error' in c)}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--set", dest="which", choices=("easy", "hard"), default="easy")
    a = ap.parse_args()
    asyncio.run(main_async(a.limit, a.which))


if __name__ == "__main__":
    main()
