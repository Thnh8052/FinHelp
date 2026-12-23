"""Round 2: the prompt in the code after the seven edits, 8 questions of round 1 and 4 others that went wrong in earlier runs. 0 API calls.  python haiku/build2.py <main folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
items = {i["id"]: i for i in v.load_items()}; full = lambda s: next(i for i in items if i.endswith(s))
vi = next(k["question"] for k in json.loads((H / "key.json").read_text(encoding="utf-8")).values() if k["question"].startswith("Biên"))
jobs = [(full(s), None) for s in ("01865", "00807", "00499", "01226", "01858", "03029", "b01_007")] + [(full("01226"), vi)] + [(full(s), None) for s in ("00956", "b03_011", "b18_001", "b04_006")]
random.Random(11).shuffle(jobs); key = {}
for n, (qid, other) in enumerate(jobs, 1):
    req = items[qid]["req"]["v6"]; msgs = req["messages"]
    if other:
        v.settings.GENERATION_PROMPT = "v6"; msgs = g.build_messages(g.build_context(req["chunks"]), other, False, req["notes"]); v.settings.GENERATION_PROMPT = "v5"
    msgs = g.tool_messages(msgs); assert g.SYSTEM_V6 in msgs[0]["content"]
    name = f"a{n:02d}"; key[name] = {"id": qid, "arm": "edited", "question": other or items[qid]["question"], "notes": req["notes"], "gold": items[qid]["gold"].get("answer")}
    (H / "items/r2" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
(H / "key2.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print({n: k["id"][-9:] + (" VI" if k["question"].startswith("Biên") else "") for n, k in key.items()})
