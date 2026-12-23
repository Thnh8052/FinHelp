"""Round 4: rules 16 and 17 reworded. The two judgement questions that went wrong three times each, 18 others once. 0 API calls.  python haiku/build4.py <main folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
ONCE = "01226,01858,00956,00438,00591,00669,02419,_01865,06655,07507,mdg_b01_001,mdg_b01_002,mdg_b01_005,mdg_b01_007,mdg_b03_011,mdg_b04_006,mdg_b18_001"
allq = v.load_items(); twice = v.pick(allq, "00499,00807")
vi = next(k["question"] for k in json.loads((H / "key.json").read_text(encoding="utf-8")).values() if k["question"].startswith("Biên"))
jobs = [(i, None) for i in v.pick(allq, ONCE)] + [(v.pick(allq, "01226")[0], vi)] + [(i, None) for i in twice * 3]
random.Random(13).shuffle(jobs); key = {}
for n, (item, other) in enumerate(jobs, 1):
    req = item["req"]["v6"]; msgs = req["messages"]
    if other:
        v.settings.GENERATION_PROMPT = "v6"; msgs = g.build_messages(g.build_context(req["chunks"]), other, False, req["notes"]); v.settings.GENERATION_PROMPT = "v5"
    msgs = g.tool_messages(msgs); assert "judge by that one" in msgs[0]["content"]
    name = f"c{n:02d}"; key[name] = {"id": item["id"], "question": other or item["question"], "notes": req["notes"], "gold": item["gold"].get("answer")}
    (H / "items/r4" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
(H / "key4.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(key), {n: k["id"][-7:] + (" VI" if k["question"].startswith("Biên") else "") for n, k in key.items()})
