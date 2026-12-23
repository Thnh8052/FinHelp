"""Round 3: the prompt in the code after the ten edits, the 30 questions of pilot30.txt and the Vietnamese 3M one. 0 API calls.  python haiku/build3.py <main folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
items = v.pick(v.load_items(), (H.parent / "pilot30.txt").read_text(encoding="utf-8").strip())
vi = next(k["question"] for k in json.loads((H / "key.json").read_text(encoding="utf-8")).values() if k["question"].startswith("Biên"))
jobs = [(i, None) for i in items] + [(next(i for i in items if i["id"].endswith("01226")), vi)]
random.Random(12).shuffle(jobs); key = {}
for n, (item, other) in enumerate(jobs, 1):
    req = item["req"]["v6"]; msgs = req["messages"]
    if other:
        v.settings.GENERATION_PROMPT = "v6"; msgs = g.build_messages(g.build_context(req["chunks"]), other, False, req["notes"]); v.settings.GENERATION_PROMPT = "v5"
    msgs = g.tool_messages(msgs); assert g.SYSTEM_V6 in msgs[0]["content"]
    name = f"b{n:02d}"; key[name] = {"id": item["id"], "question": other or item["question"], "notes": req["notes"], "gold": item["gold"].get("answer")}
    (H / "items/r3" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
(H / "key3.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print({n: k["id"][-9:] + (" VI" if k["question"].startswith("Biên") else "") for n, k in key.items()})
