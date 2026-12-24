"""One general sentence about signs in the tool lines of prompt v6, DeepSeek (RULE_NHAC_DAU.md, written before the run).
  python run_sign.py <main folder> dry | live --max-usd 0.15     live is PAID and resumable"""
import asyncio
import json
import sys

import run_c2 as c

IDS = "id_03620 id_04854 id_00591 mdg_b14_005 mdg_b16_005 mdg_b19_004".split()
AFTER, ADDED = "keep the sign it returns.", " Before calling it, check the signs: a figure printed in brackets is negative."
OUT = c.HERE / "results" / "sign" / "deepseek.jsonl"


def rows():
    loaded = c.v.load_items()
    out = []
    for end in IDS:
        i = next(i for i in loaded if i["id"].endswith(end))
        c.v.settings.GENERATION_PROMPT, c.v.settings.CALC_FORM = "v6", True
        msgs, closing, _ = c.v.sent(i, "v6")
        assert msgs[0]["content"].count(AFTER + ADDED) == 1 and closing.count(AFTER) == 0
        # the sentence is in the code since 24/12 evening: "now" is the prompt of the 350 run, without it
        base = {"id": i["id"], "set": i["set"], "question": i["question"], "messages": msgs, "closing": closing, "req": i["req"]["v6"]}
        now = [dict(msgs[0], content=msgs[0]["content"].replace(ADDED, "")), *msgs[1:]]
        out.append({"now": {**base, "messages": now}, "told": base})
    return out


async def live(rs, max_usd):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    have = {(r["id"], r["side"], r["run"]) for r in c.v._lines(OUT) if r.get("answer_raw") is not None}
    spent = sum(r["cost_usd"] for r in c.v._lines(OUT))
    for run in (1, 2, 3):
        for side in ("now", "told") if run % 2 else ("told", "now"):
            todo = [r[side] for r in rs if (r[side]["id"], side, run) not in have]
            if spent >= max_usd - 0.03:
                sys.exit(f"stopped at {spent:.4f} USD")
            for rec in await asyncio.gather(*(c.ask(r, c.ON) for r in todo)):
                assert all("inputs" in t["arguments"] for t in rec["tool_trace"] if t["name"] == "calculate"), "the old calculator was used"
                spent += rec["cost_usd"]
                with open(OUT, "a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(rec, side=side, run=run), ensure_ascii=False) + "\n")
    recs = c.v._lines(OUT)
    print(f"spent {spent:.4f} USD | answers {sum(r['answer_raw'] is not None for r in recs)} of {6 * len(rs)} | calls {sum(r['calls'] for r in recs)} | errors {[r['error'] for r in recs if r['error']]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rs = rows()
    print([r["now"]["id"] for r in rs], [len(r["told"]["messages"][0]["content"]) - len(r["now"]["messages"][0]["content"]) for r in rs])
    if sys.argv[2] == "live":
        asyncio.run(live(rs, float(sys.argv[sys.argv.index("--max-usd") + 1])))
