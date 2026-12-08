"""Trial of a reworded unlisted-company check prompt (planner.GUARD_PROMPT), measured without editing backend/: the prompt is swapped in this
process only. Production code otherwise (name_candidates, unlisted_companies, chat_completion, DeepSeek settings).

Sets (code builds them, no hand labels):
  gold_v2      the 60 Gold v2 questions whose capitalised terms name no selected company (the ones production checks). Expected: flagged
               only for the 7 questions gold marks flag_out_of_scope.
  financebench FinanceBench 150, each with its own report selected (labels from the gold file name, as e2e.py), the questions with such terms.
               Expected: nothing flagged (every question is about its report's company).
  dropped      40 Gold v2 "answer" questions (fixed seed) with every report of the first company they ask about removed from the selection.
               Expected: that company flagged.
Arms: current = production GUARD_PROMPT; reworded = the change shown to the owner 04/12/2026. For gold_v2 the current arm is the stored
production_multi_doc/results/unlisted.jsonl (asked with this prompt the same day).

Run:  backend/.venv/Scripts/python.exe versions/04_end_to_end/fix_trials/unlisted_prompt_trial.py --mode dry|live|replay [--max-usd 0.1]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E_DIR = HERE.parent
sys.path[:0] = [str(E2E_DIR.parent), str(E2E_DIR)]
os.environ.setdefault("SECRET_KEY", "throwaway_key_for_trials_only_0412")
import e2e  # noqa: E402  (imports production with backend/ as working directory)
from _shared.datasets import load_fb150, load_gold_v2, nd, norm_company  # noqa: E402

from app.modules.generation import llm_client  # noqa: E402
from app.modules.query_router import planner  # noqa: E402
from app.modules.query_router.planner import CatalogEntry, name_candidates, unlisted_companies  # noqa: E402

CURRENT = planner.GUARD_PROMPT
OLD_LINE = ("Which of these terms name a company or organisation that is NOT one of the companies of the selected reports? Treat a ticker, a former "
            "name, an abbreviation, a brand, a product or a subsidiary of a selected company as that selected company. Ignore terms that are not "
            "company names (people, places, metrics, ordinary words).")
NEW_LINE = ("Which of these terms name a company whose own figures or facts the question asks for, and that is NOT one of the companies of the "
            "selected reports? Treat a ticker, a former name, an abbreviation, a brand, a product or a subsidiary of a selected company as that "
            "selected company. Ignore organisations named only as a customer, supplier, partner, lender, regulator, government body or tax "
            "authority of a selected company, and terms that are not company names (people, places, metrics, ordinary words).")
assert CURRENT.count(OLD_LINE) == 1, "production GUARD_PROMPT changed: update the trial"
REWORDED = CURRENT.replace(OLD_LINE, NEW_LINE)
OUT = HERE / "results" / "unlisted_trial.jsonl"
SEED = 20261204


def _fb_entry(row):
    company, form, year, quarter = e2e._filing(row)
    return CatalogEntry(row["doc_name"], company, form, f"FY{year}" + (f" Q{quarter}" if quarter else ""), row["doc_name"] + ".pdf")


def cases():
    out = []
    stored = e2e._load(E2E_DIR / "production_multi_doc" / "results" / "unlisted.jsonl")
    gold = load_gold_v2()
    for r in gold:
        if r["financebench_id"] in stored:
            cat = [e2e.catalog_entry(d) for d in e2e.v2_scope(r)]
            out.append({"set": "gold_v2", "id": r["financebench_id"], "question": r["question"], "catalog": cat,
                        "expect": "flag" if r["behavior"] == "flag_out_of_scope" else "none", "stored": stored[r["financebench_id"]]["unlisted"]})
    for r in load_fb150():
        cat = [_fb_entry(r)]
        if name_candidates(r["question"], cat):
            out.append({"set": "financebench", "id": r["financebench_id"], "question": r["question"], "catalog": cat, "expect": "none"})
    pool = [r for r in gold if r["behavior"] == "answer" and r.get("companies")]
    random.Random(SEED).shuffle(pool)
    n = 0
    for r in pool:
        company = r["companies"][0]
        kept = [d for d in r["workspace"] if not nd(d).startswith(nd(company) + "_")]
        if not kept or len(kept) == len(r["workspace"]):
            continue
        cat = [e2e.catalog_entry(e2e._record(nd(d))) for d in kept]
        if not name_candidates(r["question"], cat):
            continue  # code finds no unknown name: production never asks the model (counted in the report as a code miss)
        out.append({"set": "dropped", "id": r["financebench_id"], "question": r["question"], "catalog": cat, "expect": "flag", "company": company})
        n += 1
        if n == 40:
            break
    return out


def _hit(case, names):
    if case["expect"] == "none":
        return not names
    if case["set"] == "dropped":
        key = norm_company(case["company"])
        return any(norm_company(t)[:4] in key or key[:4] in norm_company(t) for t in names)
    return bool(names)


async def ask(case, prompt):
    planner.GUARD_PROMPT = prompt
    planner._guard_cache.clear()
    calls = []
    token = llm_client.REQUEST_CALLS.set(calls)
    try:
        names = await unlisted_companies(case["question"], case["catalog"])
    finally:
        llm_client.REQUEST_CALLS.reset(token)
        planner.GUARD_PROMPT = CURRENT
    usage = {k: sum(c.get(k, 0) for c in calls) for k in llm_client.TOKEN_KEYS}
    return names, e2e.cost_usd(usage)


async def main_async(mode, max_usd):
    cs = cases()
    done = {(r["arm"], r["set"], r["id"]): r for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())} if OUT.exists() else {}
    todo = [(arm, c) for c in cs for arm in ("current", "reworded") if not (arm == "current" and c["set"] == "gold_v2") and (arm, c["set"], c["id"]) not in done]
    print(f"cases: " + ", ".join(f"{s} {sum(c['set'] == s for c in cs)}" for s in ("gold_v2", "financebench", "dropped")) + f" | calls still to make {len(todo)}")
    if mode == "dry":
        print(f"estimate <= {len(todo) * 0.0005:.3f} USD (stored checks cost 0.0003 each)")
        return
    if todo and mode == "replay":
        raise SystemExit("not all answers cached: run live")
    spent = 0.0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    for arm, c in todo:
        if spent >= max_usd:
            print("spending cap reached")
            break
        names, cost = await ask(c, REWORDED if arm == "reworded" else CURRENT)
        spent += cost
        rec = {"arm": arm, "set": c["set"], "id": c["id"], "unlisted": names, "cost_usd": cost}
        done[(arm, c["set"], c["id"])] = rec
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"spent now {spent:.4f} USD")
    for s in ("gold_v2", "financebench", "dropped"):
        sub = [c for c in cs if c["set"] == s]
        line = [f"{s} ({len(sub)}, expect {sub[0]['expect'] if sub else '-'}):"]
        for arm in ("current", "reworded"):
            got = {c["id"]: (c["stored"] if arm == "current" and s == "gold_v2" else (done.get((arm, s, c["id"])) or {}).get("unlisted")) for c in sub}
            ok = sum(_hit(c, got[c["id"]]) for c in sub if got[c["id"]] is not None)
            line.append(f"{arm} {ok}/{sum(v is not None for v in got.values())} as expected")
        print(" ".join(line))
        for c in sub:
            cur = c["stored"] if s == "gold_v2" else (done.get(("current", s, c["id"])) or {}).get("unlisted")
            new = (done.get(("reworded", s, c["id"])) or {}).get("unlisted")
            if cur is not None and new is not None and (not _hit(c, cur) or not _hit(c, new)):
                print(f"   {c['id']}: current {cur} -> reworded {new} | expect {c['expect']}{' ' + c['company'] if c.get('company') else ''} | {c['question'][:100]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dry", "live", "replay"), default="dry")
    ap.add_argument("--max-usd", type=float, default=0.1)
    a = ap.parse_args()
    asyncio.run(main_async(a.mode, a.max_usd))
