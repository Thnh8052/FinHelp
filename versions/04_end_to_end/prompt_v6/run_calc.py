"""The calculation written by code against the model's own, prompt v6 + C2, DeepSeek (RULE_CACH_TINH_DEEPSEEK.md, written before the run).
  python run_calc.py <main folder> dry | live --max-usd 0.20 | show <from> <to>     live is PAID and resumable"""
import asyncio
import copy
import json
import random
import statistics
import sys

import run_c2 as c
from proto_cach_tinh import block, reps

v, g, H = c.v, c.v.generator, c.HERE / "haiku"
LOST = 0.032  # USD: 7 answers of the first start were paid for and not saved (a check of mine stopped the run before the write); counted at the price of the dearest ones
OUT = c.HERE / "results" / "calc_deepseek.jsonl"
LABEL = {"type": "string", "description": "What the user reads for this figure: the line item in full words, in the question's language, with its period, e.g. Total debt, FY2031; add the company when there are several."}
LINE = "   - No calculation, formula or steps: they are shown under the answer, taken from `calculate`. If the measure has several definitions, say in a few words which one you used."
VI = "e270 e271 e275 e284 e285 e296 e302".split()
FORM = v.calculator.FORM_TOOL
WITH_LABEL = copy.deepcopy(FORM)
_entry = WITH_LABEL["function"]["parameters"]["properties"]["inputs"]["items"]
_entry["properties"]["label"] = LABEL
_entry["required"] = [*_entry["required"], "label"]


def without_calculation(text):
    at = text.index('   - "Calculation" (the only part')
    return text.replace(text[at:text.index("\n", at)], LINE).replace(', with "Cách tính" as the label of the calculation', "")


def rows():
    items = {i["id"]: i for i in v.load_items()}
    v.settings.GENERATION_PROMPT, v.settings.CALC_FORM = "v6", True  # after load_items, which builds both prompts and changes the setting
    tried = {x["id"] for x in json.loads((H / "key_calc.json").read_text(encoding="utf-8")).values()}
    ran = {r["id"] for r in v._lines(c.HERE / "results/run2/v6/answers.jsonl") if any(t["name"] == "calculate" and "value" in t["result"] for t in r["tool_trace"] or [])}
    rnd, cases = random.Random(2412), []
    for s, n in (("fb", 16), ("gold", 17)):
        cases += [(items[k], None) for k in rnd.sample(sorted(k for k in ran - tried if items[k]["set"] == s), n)]
    by_question = {i["question"]: i for i in items.values()}
    vi = {x["e"]: x for x in json.loads((H / "key_vi.json").read_text(encoding="utf-8")).values()}
    cases += [(by_question[vi[e]["english"]], vi[e]["question"]) for e in VI]
    rnd.shuffle(cases)
    out = []
    for i, q in cases:
        req = i["req"]["v6"]
        base = g.build_messages(g.build_context(req["chunks"]), q or i["question"], len({x["document_id"] for x in req["chunks"]}) > 1, req["notes"])
        msgs, closing = g.tool_messages(base), g.tool_messages(base, tools=False)[0]["content"]
        now = {"id": i["id"] + (":vi" if q else ""), "set": i["set"], "question": q or i["question"], "messages": msgs, "closing": closing, "req": dict(req, lang="vi" if q else req["lang"]), "gold": i["gold"].get("answer")}
        code = {**now, "messages": [dict(msgs[0], content=without_calculation(msgs[0]["content"])), *msgs[1:]], "closing": without_calculation(closing)}
        out.append({"now": now, "code": code})
    return out


async def live(rs, max_usd):
    have = {(r["id"], r["side"]) for r in v._lines(OUT) if r.get("answer_raw") is not None}
    spent = LOST + sum(r["cost_usd"] for r in v._lines(OUT))
    for n in range(0, len(rs), 5):
        need = sum((r[s]["id"], s) not in have for r in rs[n:n + 5] for s in ("now", "code"))
        if spent + 0.0048 * need > max_usd:  # both sides of a block or neither
            print(f"stopped before question {n + 1} at {spent:.4f} USD")
            break
        for side in (("now", "code") if n // 5 % 2 == 0 else ("code", "now")):  # the tool is one setting for the whole process: one side at a time
            v.calculator.FORM_TOOL = WITH_LABEL if side == "code" else FORM
            todo = [r[side] for r in rs[n:n + 5] if (r[side]["id"], side) not in have]
            for rec in await asyncio.gather(*(c.ask(r, c.ON) for r in todo)):
                spent += rec["cost_usd"]
                with open(OUT, "a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(rec, side=side), ensure_ascii=False) + "\n")
                assert side == "code" or not any('"label"' in t["arguments"] for t in rec["tool_trace"] if t["name"] == "calculate"), rec["id"]
    summary()


def summary():
    recs = v._lines(OUT)
    print(f"lost {LOST} + saved {sum(r['cost_usd'] for r in recs):.4f} USD | calls {sum(r['calls'] for r in recs)} | errors {[r['error'] for r in recs if r['error']]}")
    for side in ("now", "code"):
        R = [r for r in recs if r["side"] == side and r["answer_raw"] is not None]
        print(f"{side}: answers {len(R)} | figure 3+ times {sum(bool(reps(r['answer_shown'])) for r in R)} | median words {statistics.median(r['words'] for r in R)} | median seconds {statistics.median(r['seconds'] for r in R)} "
              f"| mean output tokens {statistics.mean(r['usage']['completion_tokens'] for r in R):.0f} | mean cost {statistics.mean(r['cost_usd'] for r in R):.5f} | blocked {sum(r['outcome'] == 'blocked' for r in R)} | tool errors {sum('error' in t['result'] for r in R for t in r['tool_trace'])}")


def show(rs, a, b):
    got = {(r["id"], r["side"]): r for r in v._lines(OUT)}
    for n, r in list(enumerate(rs, 1))[a - 1:b]:
        i = r["now"]
        print(f"\n######## {n} {i['id'][-12:]} | {i['question'][:260]}\nGOLD: {str(i['gold'])[:330]}")
        for side in ("now", "code"):
            x = got.get((i["id"], side))
            print(f"--- {side} {reps(x['answer_shown'])} {x['seconds']}s\n" + "\n".join(l for l in x["answer_shown"].split("\n") if l.strip()) if x else f"--- {side} NOT DONE")
            if x and side == "code":
                print("  [code]\n" + "\n".join(block(x, i["req"]["lang"] == "vi")))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rs = rows()
    if sys.argv[2] == "show":
        show(rs, int(sys.argv[3]), int(sys.argv[4]))
    elif sys.argv[2] == "live":
        asyncio.run(live(rs, float(sys.argv[sys.argv.index("--max-usd") + 1])))
    else:
        assert len(rs) == 40 == len({r["now"]["id"] for r in rs})
        assert all('"Calculation" (the only part' not in r["code"]["messages"][0]["content"] + r["code"]["closing"] and "Cách tính" not in r["code"]["messages"][0]["content"] for r in rs)
        assert all(r["now"]["messages"][1:] == r["code"]["messages"][1:] for r in rs)
        print([r["now"]["id"][-9:] for r in rs])
        x = next(r for r in rs if r["now"]["id"].endswith(":vi")); print(x["now"]["messages"][1]["content"][-300:], x["now"]["req"]["lang"])
        print("about", round(80 * 0.0016, 2), "USD, about 170 calls; labels add output")
