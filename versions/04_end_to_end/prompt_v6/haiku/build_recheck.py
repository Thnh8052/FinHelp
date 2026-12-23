"""e106 and e148 again: new prompt x3 and old prompt x3 each, same excerpts, neutral names. 0 API calls.  python haiku/build_recheck.py <main folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
key350 = json.loads((H / "key350.json").read_text(encoding="utf-8"))
items = {i["id"]: i for i in v.load_items()}
jobs = [(e, arm, n) for e in ("e106", "e148") for arm in ("v5", "v6") for n in (1, 2, 3)]
random.Random(12).shuffle(jobs)
for d in ("items/recheck", "answers/recheck"): (H / d).mkdir(parents=True, exist_ok=True)
key, user = {}, {}
for i, (e, arm, n) in enumerate(jobs, 1):
    v.settings.GENERATION_PROMPT = arm
    msgs = g.tool_messages(items[key350[e]["id"]]["req"][arm]["messages"])
    text = "===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:])
    if arm == "v6": assert text == (H / f"items/full/{e}.txt").read_text(encoding="utf-8"), "not the text of batch 3"
    else: assert msgs[0]["content"].startswith(g.SYSTEM_V5[:200]) and "no label or heading" not in msgs[0]["content"]
    user.setdefault(e, set()).add(text.split("===== USER =====")[1])
    key[f"r{i:02d}"] = {"question": e, "prompt": arm, "run": n}
    (H / f"items/recheck/r{i:02d}.txt").write_text(text, encoding="utf-8", newline="\n")
assert all(len(u) == 1 for u in user.values()), "the two prompts see different excerpts"
(H / "key_recheck.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
(H / "TASK_RECHECK.md").write_text((H / "TASK350.md").read_text(encoding="utf-8").replace("full/ITEM", "recheck/ITEM"), encoding="utf-8", newline="\n")
print(key)
