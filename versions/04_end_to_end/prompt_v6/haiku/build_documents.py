"""10 of the English answers that said "excerpts", with today's prompt and notes (../RULE_DOCUMENTS.md). 0 API calls.
python haiku/build_documents.py <main folder> <isolated folder>"""
import json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
said = sorted(f.stem for f in (H / "answers" / "full").glob("*.md")
              if re.search(r"\bexcerpts?\b", re.split(r"<answer_meta>|\{\"status\"", f.read_text(encoding="utf-8"))[0], re.I) and f.stem not in ("e078", "e135"))
names = random.Random(14).sample(said, 10); key = {}
rows = sorted([("fb", r) for r in v.e2e.load_fb150()] + [("gold", r) for r in v.e2e.load_gold_v2()], key=lambda x: x[1]["financebench_id"])
random.Random(350).shuffle(rows); item = {f"e{n:03d}": r for n, r in enumerate(rows, 1)}
unlisted = {r["id"]: r["unlisted"] for r in v._lines(v.UNLISTED) if r["arm"] == "approved" and r["set"] == "gold_v2"}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
for n, e in enumerate(names, 1):
    s, row = item[e]; req = v.requests(s, row, unlisted.get(row["financebench_id"], []))["v6"]; msgs = g.tool_messages(req["messages"])
    assert 'Call the sources "the documents"' in msgs[0]["content"] and "VIETNAMESE" not in msgs[0]["content"], e
    (O / "items" / f"d{n:02d}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"d{n:02d}"] = {"e": e, "question": row["question"], "gold": row.get("answer"), "notes": req.get("notes")}
(H / "key_documents.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(said), "said it")
for k, x in key.items(): print(k, x["e"], "|", x["question"][:330], "\n   GOLD", str(x["gold"])[:420], "\n   NOTES", x["notes"])
