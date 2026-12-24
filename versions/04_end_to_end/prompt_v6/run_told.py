"""What the C2 calculator says when a figure is missing: old and new wording, 9 questions, 3 runs a side, DeepSeek (RULE_LOI_DAN.md, written before the run).
  python run_told.py <main folder> live --max-usd 0.25     PAID, resumable
  python run_told.py <main folder> blind <from> <to>       the answers mixed, sides hidden, 0 calls
  python run_told.py <main folder> again <id ending> <times>   PAID: one question with the backend as it is now, always asks again
The new wording has been in the backend since 24/12, so `live` now refuses to start: the old side is gone."""
import asyncio
import json
import random
import re
import sys

import run_c2 as c

IDS = "mdg_sup_001 mdg_b10_015 mdg_sup_007 mdg_b01_005 mdg_b04_017 financebench_id_00216 financebench_id_00711 financebench_id_04103 mdg_b15_011".split()
ONCE = "explain this gap once, in the opening sentence; in the conclusion, only say in a few words what it leaves open."
SWAP = ((", and tell the user which figure is missing.", ". In the answer, " + ONCE), (": tell the user which figure is missing.", ": in the answer, " + ONCE))
OUT = c.HERE / "results" / "told" / "answers.jsonl"
_form = c.v._form


def _new(arguments):
    reply, filled = _form(arguments)
    text = json.dumps(reply, ensure_ascii=False)
    for a, b in SWAP:
        text = text.replace(a, b)
    assert "tell the user which" not in text
    return json.loads(text), filled


def done():
    return [r for r in c.v._lines(OUT) if r.get("answer_raw") is not None] if OUT.exists() else []


async def live(rows, max_usd):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    old, _ = _form(json.dumps({"inputs": [{"name": "a", "value": "missing"}], "expression": "a"}))
    assert "tell the user which" in old["error"], "the backend already says the new wording: nothing to compare"
    c.v.settings.GENERATION_PROMPT, c.v.settings.CALC_FORM = "v6", True
    spent, failed, have = 0.0, 0, {(r["id"], r["arm"], r["run"]) for r in done()}

    async def one(row, arm, run):
        nonlocal spent, failed
        if spent >= max_usd - 0.03 or failed >= 5:  # nine answers go out together, about 0.03 USD
            return
        rec = dict(await c.ask(row, c.ON), arm=arm, run=run)
        spent, failed = spent + rec["cost_usd"], failed + 1 if rec["error"] else 0
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    for run in (1, 2, 3):
        for arm in ("old", "new") if run % 2 else ("new", "old"):
            c.v._form = _new if arm == "new" else _form
            await asyncio.gather(*(one(r, arm, run) for r in rows if (r["id"], arm, run) not in have))
    recs = done()
    said = lambda r: json.dumps([t["result"] for t in r["tool_trace"]])
    print(f"spent {spent:.4f} USD of {max_usd} | answers {len(recs)} of {6 * len(rows)} | calls {sum(r['calls'] for r in recs)} | failures in a row {failed}")
    for arm in ("old", "new"):
        mine = [r for r in recs if r["arm"] == arm]
        print(arm, len(mine), "| old wording received", sum("tell the user which" in said(r) for r in mine), "| new wording received", sum("this gap once" in said(r) for r in mine))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[2] == "blind":
        recs = sorted(done(), key=lambda r: (r["id"], r["arm"], r["run"]))
        random.Random(24).shuffle(recs)
        recs.sort(key=lambda r: IDS.index(r["id"].split(":")[-1]))
        last = None
        for n, r in list(enumerate(recs, 1))[int(sys.argv[3]) - 1:int(sys.argv[4])]:
            if r["id"] != last:
                print(f"\n################ {r['id']}\nQ: {r['question'][:330]}")
                last = r["id"]
            print(f"=== {n}\n" + re.sub("\n+", "\n", re.sub(r"<answer_meta>.*", "", r.get("answer_shown") or r["answer_raw"], flags=re.S)).strip())
    elif sys.argv[2] == "again":
        row = next(r for r in c.items(c.v.load_items()) if r["id"].endswith(sys.argv[3]))
        c.v.settings.GENERATION_PROMPT, c.v.settings.CALC_FORM = "v6", True  # after items(): building the questions sets the prompt back to v5

        async def again():
            recs = []
            for _ in range(int(sys.argv[4])):  # one after another: answers asked at the same moment come out nearly the same
                recs.append(await c.ask(row, c.ON))
                assert all("inputs" in t["arguments"] for t in recs[-1]["tool_trace"] if "expression" in t["arguments"]), "the old calculator was used"
            return recs

        for r in asyncio.run(again()):
            with open(OUT.parent / "again.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"=== {r['id']} calls {r['calls']} usd {r['cost_usd']:.4f} error {r['error']}")
            for t in r["tool_trace"]:
                print("  tool:", t["arguments"][:700], "->", json.dumps(t["result"], ensure_ascii=False)[:200])
            print(re.sub("\n+", "\n", r["answer_raw"] or ""))
    else:
        rows = [r for r in c.items(c.v.load_items()) if r["id"].split(":")[-1] in IDS]
        assert len(rows) == 9
        asyncio.run(live(rows, float(sys.argv[sys.argv.index("--max-usd") + 1])))
