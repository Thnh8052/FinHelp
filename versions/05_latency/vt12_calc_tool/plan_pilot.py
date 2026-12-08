"""VT-12f: tool mode with the hidden plan round (backend feat/latency-step1 c1f7726, ANSWER_MODE=tool), on the questions tool mode got wrong plus
controls. Owner approved 08/12/2026 (about 0.2 USD). Rule written before the run: at least half of the earlier tool-mode failures right, at most 1
control lost, median answer seconds up by at most 1.5 s.

  FinanceBench (graded by hand): the 8 questions tool mode got wrong (original wording) + 8 controls both modes got right; same 6 excerpts as VT-12.
  Gold v2 (judged by judge.py): the 8 questions SYSTEM_V5_NT + forced tool lost against thinking on + 12 controls both got right.
Everything goes through the worktree's generator.generate_answer (production prompt building, tool loop, plan round).

  --live --max-usd X
"""
import argparse
import asyncio
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE / "results" / "plan_pilot"  # --out plan_pilot2 for the merged plan round (backend d2839d7)
SEED = 20261208

sys.path.insert(0, str(HERE))
import run as vt12  # noqa: E402  (FinanceBench questions, excerpts; puts the worktree backend first on sys.path when set up)

FB_FAILED = ["financebench_id_02608", "financebench_id_00283", "financebench_id_00605", "financebench_id_00606", "financebench_id_00651",
             "financebench_id_01902", "financebench_id_01911", "financebench_id_02419"]
MULTI_LOST = ["mdg_b04_008", "mdg_sup_013", "mdg_b07_005", "fb_expert_007", "fb_expert_009", "fb_expert_011", "mdg_b13_012", "mdg_b16_007"]


def fb_controls():
    rows = [json.loads(line) for name in ("grades.jsonl", "grades_hard.jsonl") for line in open(HERE / "results" / name, encoding="utf-8")]
    both = sorted(r["id"] for r in rows if r["on"] and r["tool"])
    return random.Random(SEED).sample(both, 8)


def multi_controls():
    def load(p):
        return {r["id"]: r["grade"] for r in map(json.loads, open(p, encoding="utf-8"))}
    on = load(HERE.parent.parent / "04_end_to_end" / "production_multi_doc" / "results" / "judge_luna.jsonl")
    nt = load(HERE / "results" / "multi_nt_req_200" / "judge_luna.jsonl")
    both = sorted(i for i in on if on[i] == "correct" and nt[i] == "correct")
    return random.Random(SEED).sample(both, 12)


async def run_fb(settings, generator, llm_client, calculator, max_usd):
    picked = {r["id"]: (r, g) for r, g in vt12.select_questions() + vt12.select_questions("hard")}
    by_id = {c["chunk_id"]: c for c in vt12.load_audit_chunks("st1024_chandra", "eval_84")}
    ids = [(i, "failed") for i in FB_FAILED] + [(i, "control") for i in fb_controls()]
    out, spent = [], 0.0
    for qid, group in ids:
        row, g = picked[qid]
        rec = await ask(generator, llm_client, calculator, g["question"], vt12.context_chunks(row, by_id))
        rec.update({"id": qid, "group": group, "question": g["question"], "gold_answer": g["answer"]})
        out.append(rec)
        spent += rec["usd_peak"]
        print(f"  fb {qid} {group} {rec['sec']}s plan {rec['plan_sec']}s", flush=True)
        if spent > max_usd:
            break
    (RES / "fb_answers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    return spent


async def ask(generator, llm_client, calculator, question, chunks, notes=None):
    calls, plans = [], []
    t1, t2 = llm_client.REQUEST_CALLS.set(calls), calculator.PLANS.set(plans)
    t0 = time.perf_counter()
    try:
        answer = await generator.generate_answer(question, chunks, notes, mode="tool")
    finally:
        llm_client.REQUEST_CALLS.reset(t1)
        calculator.PLANS.reset(t2)
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    plan_calls = [c for c in calls if c["purpose"] == "answer_plan"]
    return {"answer": answer, "plan": plans[0] if plans else None, "sec": round(time.perf_counter() - t0, 2),
            "plan_sec": plan_calls[0]["seconds"] if plan_calls else None, "rounds": len(calls) - len(plan_calls),
            "usage": usage, "usd_peak": round(vt12.usd_peak(usage), 6)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--max-usd", type=float, default=0.25)
    ap.add_argument("--multi-only", action="store_true", help="skip the FinanceBench part (already answered)")
    ap.add_argument("--out", default="plan_pilot")
    a = ap.parse_args()
    global RES
    RES = HERE / "results" / a.out
    RES.mkdir(parents=True, exist_ok=True)
    settings, generator, llm_client, calculations = vt12.setup_backend()  # worktree backend first, cwd backend/ (.env)
    from app.modules.generation import calculator
    assert "Before anything else, write a short plan" in generator.CALC_LINES, "not the worktree backend"
    settings.ANSWER_MODE = "tool"
    if not a.multi_only:
        spent = asyncio.run(run_fb(settings, generator, llm_client, calculator, a.max_usd / 2))
        print(f"FinanceBench part spent {spent:.4f} USD (peak prices)")

    # Gold v2 through e2e.py, with the already-imported worktree `app` package
    sys.path.insert(0, str(HERE.parent.parent / "04_end_to_end"))
    import e2e
    import multi_tool as mt
    assert e2e.generator is generator, "e2e must use the worktree backend"
    plans = {}
    real = generator.generate_answer

    async def with_plan(question, chunks, notes=None, max_tokens=1500, mode=None):
        found = []
        token = calculator.PLANS.set(found)
        try:
            return await real(question, chunks, notes, max_tokens, mode)
        finally:
            calculator.PLANS.reset(token)
            plans[question] = found[0] if found else None

    generator.generate_answer = with_plan
    out = RES / "multi"
    out.mkdir(parents=True, exist_ok=True)
    import shutil
    if not (out / "unlisted.jsonl").exists():
        shutil.copy(mt.OLD / "unlisted.jsonl", out / "unlisted.jsonl")
    wanted = set(MULTI_LOST) | set(multi_controls())
    rows = [r for r in e2e.load_gold_v2() if r["financebench_id"] in wanted]
    groups = {i: "lost" for i in MULTI_LOST} | {i: "control" for i in wanted - set(MULTI_LOST)}
    (out / "groups.json").write_text(json.dumps(groups, indent=1), encoding="utf-8")
    print(json.dumps(e2e.run(e2e.MULTI, rows, "live", out, a.max_usd if a.multi_only else a.max_usd / 2, concurrency=4), indent=2))
    old = json.loads((out / "plans.json").read_text(encoding="utf-8")) if (out / "plans.json").exists() else {}
    (out / "plans.json").write_text(json.dumps(old | plans, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
