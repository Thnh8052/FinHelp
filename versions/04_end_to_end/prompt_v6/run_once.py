"""One sentence of rule 16 changed, prompt v6 + C2, 45 questions, DeepSeek (RULE_LAP_Y.md, written before the run).

  python run_once.py <main folder> dry | live --max-usd 0.25      PAID, resumable
  python run_once.py <main folder> show <from> <to>               old and new answer, 0 calls
"""
import asyncio
import json
import random
import re
import sys

import run_c2 as c

OLD = "It does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again."
NEW = ("Outside the table, it gives the result once and does not list the inputs or the steps again. Explain a missing figure once; mention it again, in a few words, "
       "only when the conclusion would mislead without it.")
TWICE = "00288 00566 00822 01487 01009 01474 00669 00720 fb_expert_005".split()
MISSING = "mdg_b01_005 mdg_sup_001 00711 mdg_b17_012 09724 mdg_sup_007 04103 mdg_b16_012 mdg_b04_017 mdg_b15_011 mdg_b10_015".split()
OTHER = "mdg_b04_005 mdg_sup_020 mdg_b20_005 mdg_b04_008 mdg_b08_017 mdg_b18_006 mdg_b08_008 mdg_b18_001 00917 01858".split()
FAULT = "00606 mdg_b03_011 mdg_b08_003 mdg_b13_014 s02_near_figure_vi mdg_b07_006 00685 mdg_b04_015 00216 04171 04980 00070 mdg_b14_003 00651 01484 mdg_b03_010".split()  # wrong, or another fault
OUT = c.HERE / "results" / "once" / "v6_once.jsonl"


def pick(rows):
    named = lambda names: [next(r for r in rows if r["id"].endswith(n)) for n in names]
    bad = named(TWICE + MISSING + OTHER)
    taken = {r["id"] for r in bad + named(FAULT)}
    good = random.Random(45).sample(sorted((r for r in rows if r["id"] not in taken), key=lambda r: r["id"]), 15)
    return [dict(r, kind=k) for k, rs in (("twice", bad[:9]), ("missing", bad[9:20]), ("other", bad[20:]), ("good", good)) for r in rs]


def changed(row):
    swap = lambda t: t.replace(OLD, NEW)
    assert row["messages"][0]["content"].count(OLD) == row["closing"].count(OLD) == 1, row["id"]
    return dict(row, messages=[dict(row["messages"][0], content=swap(row["messages"][0]["content"])), *row["messages"][1:]], closing=swap(row["closing"]))


def done():
    return {r["id"]: r for r in c.v._lines(OUT) if r.get("answer_raw") is not None} if OUT.exists() else {}


async def live(rows, max_usd):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c.v.settings.GENERATION_PROMPT, c.v.settings.CALC_FORM = "v6", True
    spent, failed, sem, have = 0.0, 0, asyncio.Semaphore(8), done()

    async def one(row):
        nonlocal spent, failed
        async with sem:
            if spent >= max_usd or failed >= 5:
                return
            rec = dict(await c.ask(row, c.ON), arm="v6_once", kind=row["kind"])
            spent, failed = spent + rec["cost_usd"], failed + 1 if rec["error"] else 0
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    await asyncio.gather(*(one(r) for r in rows if have.get(r["id"], {}).get("key") != c.key(r, c.ON)))
    recs = done().values()
    print(f"spent {spent:.4f} USD of {max_usd} | answers {len(recs)} of {len(rows)} | calls {sum(r['calls'] for r in recs)} | failures in a row {failed}")


def text(r):
    return re.sub("\n+", "\n", re.sub(r"<answer_meta>.*", "", r.get("answer_shown") or r["answer_raw"], flags=re.S)).strip()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[2] == "show":
        old, new = c.load(c.ON), done()
        for n, r in list(enumerate(sorted(new.values(), key=lambda r: ("missing", "twice", "other", "good").index(r["kind"])), 1))[int(sys.argv[3]) - 1:int(sys.argv[4])]:
            print(f"\n######## {n} [{r['kind']}] {r['id']}\nQ: {r['question'][:260]}\n--- OLD {len(text(old[r['id']]).split())} words\n{text(old[r['id']])}\n--- NEW {len(text(r).split())} words\n{text(r)}")
    else:
        rows = c.items(c.v.load_items())
        old = c.load(c.ON)
        assert all(old[r["id"]]["key"] == c.key(r, c.ON) for r in rows), "the stored C2 answers were written from other requests"
        chosen = [changed(r) for r in pick(rows)]
        assert len({r["id"] for r in chosen}) == 45
        cost = sum(old[r["id"]]["cost_usd"] for r in chosen)
        print("45 questions |", {k: [r["id"][-11:] for r in chosen if r["kind"] == k] for k in ("good",)}, f"| the same 45 cost {cost:.3f} USD and {sum(old[r['id']]['calls'] for r in chosen)} calls last time")
        if sys.argv[2] == "live":
            asyncio.run(live(chosen, float(sys.argv[sys.argv.index("--max-usd") + 1])))
