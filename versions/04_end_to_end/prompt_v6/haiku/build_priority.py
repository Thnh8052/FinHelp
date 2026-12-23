"""12 questions whose remaining notes differ from the rules, with and without the sentence that puts notes above the rules (../RULE_BO_CAU_UU_TIEN.md). 0 API calls.
python haiku/build_priority.py <main folder> <isolated folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
LINE = " If the application adds notes for this question, they win over the rules below, except rules 1, 2 and 5."
E = "e029 e223 e231 e281 e282 e108 e241 e250 e345 e220 e008 e117".split()
order = sorted(v.load_items(), key=lambda i: i["id"]); random.Random(350).shuffle(order); item = {f"e{n:03d}": i for n, i in enumerate(order, 1)}
runs = [(e, w) for e in E for w in ("with", "without")]; random.Random(23).shuffle(runs); key = {}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
for n, (e, w) in enumerate(runs, 1):
    it = item[e]; notes = it["req"]["v6"]["notes"]; msgs = g.tool_messages(it["req"]["v6"]["messages"]); s = msgs[0]["content"]; assert s.count(LINE) == 1 and notes, e
    s = s if w == "with" else s.replace(LINE, "")
    (O / "items" / f"p{n:02d}.txt").write_text("===== SYSTEM =====\n" + s + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"p{n:02d}"] = {"e": e, "line": w, "question": it["question"], "gold": it["gold"].get("answer"), "notes": notes}
(H / "key_priority.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(key), "runs"); print(s[:420])
