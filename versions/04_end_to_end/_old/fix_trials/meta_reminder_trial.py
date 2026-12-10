"""Trial of a one-line reminder at the end of the user message ("End your reply with the <answer_meta> block."), measured without editing
backend/: generator.build_messages is wrapped in this process only; generate_answer, chat_completion and the DeepSeek settings are production's.

Questions: every answer of production_multi_doc and production_single_doc that came back without a valid <answer_meta> block (the same
request rebuilt by e2e.build_request, its sha checked against the stored one).
Arms: control = the same request again (a missing block may be chance), reminder = the request with the line added.
Measured: answers with a valid block; status; length of the visible answer.

Run:  backend/.venv/Scripts/python.exe versions/04_end_to_end/fix_trials/meta_reminder_trial.py --mode dry|live|replay [--max-usd X]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E_DIR = HERE.parent
sys.path[:0] = [str(E2E_DIR.parent), str(E2E_DIR)]
os.environ.setdefault("SECRET_KEY", "throwaway_key_for_trials_only_0412")
import e2e  # noqa: E402
from _shared.datasets import load_fb150, load_gold_v2  # noqa: E402

from app.modules.generation import generator, llm_client  # noqa: E402

REMINDER = "\n\nEnd your reply with the <answer_meta> block."
RUNS = ("production_multi_doc", "production_single_doc")
OUT = HERE / "results" / "meta_trial.jsonl"
_real_build = generator.build_messages


def _with_reminder(*args, **kwargs):
    msgs = _real_build(*args, **kwargs)
    return msgs[:-1] + [{**msgs[-1], "content": msgs[-1]["content"] + REMINDER}]


def cases():
    out = []
    for run in RUNS:
        rows = {r["financebench_id"]: r for r in (load_gold_v2() if run == e2e.MULTI else load_fb150())}
        res = E2E_DIR / run / "results"
        unl = {k: v["unlisted"] for k, v in e2e._load(res / "unlisted.jsonl").items()}
        for rec in e2e._load(res / "answers.jsonl").values():
            if rec.get("answer_raw") and not rec.get("meta_valid"):
                row = rows[rec["id"]]
                req = e2e.build_request(run, row, **({"unlisted": unl.get(rec["id"], [])} if run == e2e.MULTI else {}))
                assert req["request_sha"] == rec["request_sha"], rec["id"]
                out.append({"run": run, "id": rec["id"], "row": row, "req": req})
    return out


async def ask(case, arm):
    generator.build_messages = _with_reminder if arm == "reminder" else _real_build
    try:
        req = case["req"]
        calls = []
        token = llm_client.REQUEST_CALLS.set(calls)
        try:
            raw = await generator.generate_answer(case["row"]["question"], req["chunks"], req["notes"], e2e.MAX_TOKENS)
        finally:
            llm_client.REQUEST_CALLS.reset(token)
    finally:
        generator.build_messages = _real_build
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    text, meta = generator.split_answer(raw)
    return {"arm": arm, "run": case["run"], "id": case["id"], "answer_raw": raw, "meta_valid": bool((meta or {}).get("valid")),
            "status": (meta or {}).get("status"), "visible_chars": len(text), "usage": usage, "cost_usd": e2e.cost_usd(usage)}


async def main_async(mode, max_usd, concurrency):
    cs = cases()
    done = {(r["arm"], r["run"], r["id"]): r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else {}
    todo = [(arm, c) for c in cs for arm in ("control", "reminder") if (arm, c["run"], c["id"]) not in done]
    est = sum(e2e.estimate_usd(c["req"]["messages"], 1500) for arm, c in todo)
    print(f"questions {len(cs)} (" + ", ".join(f"{r} {sum(c['run'] == r for c in cs)}" for r in RUNS) + f") | calls still to make {len(todo)} | upper estimate {est:.3f} USD")
    if mode == "dry":
        return
    if todo and mode == "replay":
        raise SystemExit("not all answers cached: run live")
    spent, sem = [0.0], asyncio.Semaphore(concurrency)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    async def one(arm, c):
        async with sem:
            if spent[0] >= max_usd:
                return
            rec = await ask(c, arm)
            spent[0] += rec["cost_usd"]
            done[(arm, c["run"], c["id"])] = rec
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    await asyncio.gather(*(one(arm, c) for arm, c in todo))
    print(f"spent now {spent[0]:.4f} USD")
    stored = {(c["run"], c["id"]): e2e._load(E2E_DIR / c["run"] / "results" / "answers.jsonl")[c["id"]] for c in cs}
    for arm in ("control", "reminder"):
        recs = [done.get((arm, c["run"], c["id"])) for c in cs]
        recs = [r for r in recs if r]
        print(f"{arm}: valid block {sum(r['meta_valid'] for r in recs)}/{len(recs)} | statuses "
              f"{ {s: sum(r['status'] == s for r in recs) for s in sorted({r['status'] for r in recs}, key=str)} } | visible chars mean "
              f"{sum(r['visible_chars'] for r in recs) / max(1, len(recs)):.0f} (stored answers {sum(len(stored[(c['run'], c['id'])]['answer_shown']) for c in cs) / len(cs):.0f})")
    for c in cs:
        a, b = done.get(("control", c["run"], c["id"])), done.get(("reminder", c["run"], c["id"]))
        if a and b:
            print(f"   {c['run'][11:]} {c['id']}: control {a['meta_valid']} {a['status']} | reminder {b['meta_valid']} {b['status']} | stored shown {stored[(c['run'], c['id'])]['answer_shown'][:70]!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dry", "live", "replay"), default="dry")
    ap.add_argument("--max-usd", type=float, default=0.15)
    ap.add_argument("--concurrency", type=int, default=4)
    a = ap.parse_args()
    asyncio.run(main_async(a.mode, a.max_usd, a.concurrency))
