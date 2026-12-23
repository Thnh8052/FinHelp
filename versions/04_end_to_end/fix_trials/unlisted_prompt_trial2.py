"""Second trial of the unlisted-company check (planner.GUARD_PROMPT), 23/12/2026: the wording the owner approved that day against the one before it,
on the question sets of unlisted_prompt_trial.py (04/12: gold_v2 60, financebench 42, dropped 40). Both arms are asked now: the API's model changed
on 14/12, so the answers stored on 04/12 are not comparable.

Rule, written before the run: the new wording is kept when it wrongly flags fewer of the questions that need nobody else's report, and misses at most
one more of the questions that do (the "dropped" set and the gold questions marked flag_out_of_scope).

Run:  backend/.venv/Scripts/python.exe versions/04_end_to_end/fix_trials/unlisted_prompt_trial2.py <folder holding backend/.env and the data of versions/> [--live --max-usd 0.15]
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"  # the code under test: this checkout's
ap = argparse.ArgumentParser()
ap.add_argument("data_root")
ap.add_argument("--live", action="store_true")
ap.add_argument("--max-usd", type=float, default=0.15)
args = ap.parse_args()
DATA = Path(args.data_root).resolve()
os.environ.setdefault("SECRET_KEY", "throwaway_key_for_trials_only_2312")
if args.live:
    from dotenv import dotenv_values

    os.environ["DEEPSEEK_API_KEY"] = dotenv_values(DATA / "backend" / ".env").get("DEEPSEEK_API_KEY") or ""
sys.path[:0] = [str(BACKEND), str(DATA / "versions"), str(DATA / "versions" / "04_end_to_end"), str(DATA / "versions" / "04_end_to_end" / "fix_trials")]
import _shared.datasets as datasets  # noqa: E402

datasets.BACKEND_DIR = BACKEND
from app.modules.query_router import planner  # noqa: E402

assert BACKEND in Path(planner.__file__).resolve().parents
APPROVED = planner.GUARD_PROMPT
BEFORE = APPROVED.replace("name a company whose own report would be needed to answer, and that is NOT", "name a company or organisation that is NOT").replace(
    " and organisations that only play a part in what is asked about a selected company (regulator, government, customer, supplier, acquired business)", "")
planner.GUARD_PROMPT = BEFORE  # the first trial checks at import that production still has the wording it was written against
import unlisted_prompt_trial as first  # noqa: E402

e2e, llm_client = first.e2e, first.llm_client
OUT = HERE / "results" / "unlisted_trial2.jsonl"
SETS = ("gold_v2", "financebench", "dropped")


async def main() -> None:
    cases = first.cases()
    done = {(r["arm"], r["set"], r["id"]): r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else {}
    arms = {"before": BEFORE, "approved": APPROVED}
    todo = {arm: [c for c in cases if (arm, c["set"], c["id"]) not in done] for arm in arms}
    n = sum(map(len, todo.values()))
    print("cases", {s: (sum(c["set"] == s for c in cases), sum(c["set"] == s and c["expect"] == "flag" for c in cases)) for s in SETS}, "(all, to be flagged) | calls to make", n,
          f"| about {n * 0.0003:.3f} USD")
    if args.live and n:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        gate, spent = asyncio.Semaphore(8), 0.0

        async def ask(arm, c):
            nonlocal spent
            async with gate:
                if spent >= args.max_usd:
                    return
                calls = []
                token = llm_client.REQUEST_CALLS.set(calls)
                try:
                    names = await planner.unlisted_companies(c["question"], c["catalog"])
                finally:
                    llm_client.REQUEST_CALLS.reset(token)
                cost = e2e.cost_usd({k: sum(x.get(k, 0) for x in calls) for k in llm_client.TOKEN_KEYS})
                spent += cost
                if any(x.get("status") != "ok" for x in calls):
                    print("call failed, not stored:", c["id"])
                    return
                rec = {"arm": arm, "set": c["set"], "id": c["id"], "unlisted": names, "cost_usd": cost}
                done[(arm, c["set"], c["id"])] = rec
                with open(OUT, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        for arm, prompt in arms.items():  # one wording at a time: the prompt and its cache are shared by the whole process
            planner.GUARD_PROMPT = prompt
            planner._guard_cache.clear()
            await asyncio.gather(*(ask(arm, c) for c in todo[arm]))
        print(f"spent {spent:.4f} USD")
    if not done:
        return
    for s in SETS:
        for expect in ("none", "flag"):
            sub = [c for c in cases if c["set"] == s and c["expect"] == expect]
            if sub:
                got = {arm: {c["id"]: done[(arm, s, c["id"])]["unlisted"] for c in sub if (arm, s, c["id"]) in done} for arm in arms}
                print(f"{s}, expected {expect}: " + ", ".join(f"{arm} {sum(first._hit(c, got[arm][c['id']]) for c in sub if c['id'] in got[arm])}/{len(got[arm])} right" for arm in arms))
                for c in sub:
                    two = [got[arm].get(c["id"]) for arm in arms]
                    if None not in two and not all(first._hit(c, x) for x in two):
                        print(f"   {c['id']}: before {two[0]} -> approved {two[1]} | {c.get('company', '')} | {c['question'][:150]}")


sys.stdout.reconfigure(encoding="utf-8")
asyncio.run(main())
