"""Questions 251-350 with the prompt in the code (rule 9 has one more sentence than in 1-250), into an isolated folder. 0 API calls.  python haiku/build_last100.py <main folder> 251 350 <isolated folder>"""
import hashlib, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H = v.generator, Path(__file__).resolve().parent
first, last = int(sys.argv[2]), int(sys.argv[3])
O = Path(sys.argv[4])
order = sorted(v.load_items(), key=lambda i: i["id"]); random.Random(350).shuffle(order)
kf = H / "key_251_350.json"; key = {}
stamp = hashlib.sha256((g.SYSTEM_V6 + g.TOOL_LINES_V6).encode()).hexdigest()[:16]
assert all(k["prompt"] == stamp for k in key.values()), "the prompt changed since an earlier batch"
for n, item in list(enumerate(order, 1))[first - 1:last]:
    req = item["req"]["v6"]; name = f"e{n:03d}"
    base = {"id": item["id"], "question": item["question"], "notes": req.get("notes"), "gold": item["gold"].get("answer"), "prompt": stamp}
    if not req["messages"]:  # the application answers this one itself, without the model
        key[name] = base | {"fixed": True}; continue
    msgs = g.tool_messages(req["messages"])
    assert "no label or heading" in msgs[0]["content"]
    key[name] = base
    (O / "items" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
kf.write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print("answered by the application itself:", [(n, k["id"]) for n, k in key.items() if k.get("fixed")], "in all 350:", sum(not i["req"]["v6"]["messages"] for i in order))
print(len(key), "prompt", stamp, "| FinanceBench", sum(k["id"].startswith("fin") for k in key.values()))
