"""Four questions that name no year, over two annual reports of one company, with and without the three notes (../RULE_KHONG_NEU_NAM.md). 0 API calls.
python haiku/build_noyear.py <main folder> <isolated folder>"""
import json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
BAD = ("The question is about these sources:", "Shown to the user above your answer, so use it and do not repeat it:", "End the answer with one short sentence telling the user")
Q = {"e202": "What was Costco's total revenue?", "e030": "How much long-term debt does Lockheed Martin have?",
     "e200": "What was eBay's operating margin?", "e225": "Lợi nhuận ròng của Johnson & Johnson là bao nhiêu?"}
rows = sorted([("fb", r) for r in v.e2e.load_fb150()] + [("gold", r) for r in v.e2e.load_gold_v2()], key=lambda x: x[1]["financebench_id"])
random.Random(350).shuffle(rows); item = {f"e{n:03d}": r for n, r in enumerate(rows, 1)}
texts = {}
v.settings.GENERATION_PROMPT = "v6"
for e, q in Q.items():
    s, row = item[e]; assert s == "gold"; print(e, "|", row["question"], "->", q)
    req = v.e2e.build_request(v.e2e.MULTI, {**row, "question": q}, []); print("  notes:", *req["notes"], sep="\n   * ")
    many = len({c["document_id"] for c in req["chunks"]}) > 1; assert many and req["messages"]
    for arm in ("with", "without"):
        notes = [n for n in req["notes"] if arm == "with" or not n.startswith(BAD)]
        msgs = g.tool_messages(g.build_messages(g.build_context(req["chunks"]), q, many, notes))
        texts[e, arm] = "===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:])
    a, b = (texts[e, x].split("\n") for x in ("with", "without")); gone = [l for l in a if l not in b]
    assert gone and all(l.startswith("- ") and l[2:].startswith(BAD) or l.startswith("Notes for this question") for l in gone), gone
    assert not any(x in texts[e, "without"] for x in BAD)
runs = [k for k in texts for _ in range(3)]; random.Random(11).shuffle(runs); key = {}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
for n, (e, arm) in enumerate(runs, 1):
    (O / "items" / f"y{n:02d}.txt").write_text(texts[e, arm], encoding="utf-8", newline="\n"); key[f"y{n:02d}"] = {"e": e, "question": Q[e], "notes": arm}
(H / "key_noyear.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(key), "runs")
