"""Round 5: the conclusion has no label, the tool is never named. 10 questions that got a label before + 10 drawn at random that the new prompt never saw. 0 API calls.  python haiku/build5.py <main folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
LABEL = "01226,00499,00807,00956,00591,_01865,07507,mdg_b04_006,02419"
allq = v.load_items(); ids = [i["id"] for i in allq]
J = lambda n: json.loads((H / n).read_text(encoding="utf-8"))
vi = next(k["question"] for k in J("key.json").values() if k["question"].startswith("Biên"))
seen = set((H.parent / "pilot30.txt").read_text().strip().split(",")) | {k["id"] for n in ("key", "key2", "key3", "key4") for k in J(n + ".json").values()} | {i for i in ids if i in (H.parent / "pilot15.py").read_text(encoding="utf-8")}
# drawn only from questions the older studies already used, so the sealed ones stay closed
pool = [i for i in sorted(J("used_ids.json")) if i not in seen]; rng = random.Random(23)
fresh = rng.sample([i for i in pool if i.startswith("fin")], 5) + rng.sample([i for i in pool if not i.startswith("fin")], 5)
jobs = [(i, None, "label") for i in v.pick(allq, LABEL)] + [(v.pick(allq, "01226")[0], vi, "label")] + [(i, None, "fresh") for i in allq if i["id"] in fresh]
rng.shuffle(jobs); key = {}
for n, (item, other, why) in enumerate(jobs, 1):
    req = item["req"]["v6"]; msgs = req["messages"]
    if other:
        v.settings.GENERATION_PROMPT = "v6"; msgs = g.build_messages(g.build_context(req["chunks"]), other, False, req["notes"]); v.settings.GENERATION_PROMPT = "v5"
    msgs = g.tool_messages(msgs); assert "no label or heading" in msgs[0]["content"] and "Never mention the tool" in msgs[0]["content"]
    name = f"d{n:02d}"; key[name] = {"id": item["id"], "group": why, "question": other or item["question"], "notes": req["notes"], "gold": item["gold"].get("answer")}
    (H / "items/r5" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
(H / "key5.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(key), {n: (k["group"][0], k["id"][-7:]) for n, k in key.items()})
