"""Round 2 of ../RULE_BON_CHO.md: rule 9 alone (3 questions, 2 more runs a side) and a shorter rule 15 (8 questions). 0 API calls.
python haiku/build_four2.py <main folder> <isolated folder>"""
import copy, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
from app.modules.chat import orchestrator as orch
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
RULE_9 = ("when both are in the excerpts, otherwise the closing balance.",
          "when both are in the excerpts, otherwise the closing balance. When several sides are compared and one of them has only its closing balance, use the closing balance for all of them.")
RULE_15 = ("give just that answer, as a list or table when several items are asked for, and stop there.",
           "answer clearly and briefly, as a list or table when several items are asked for, and add only what a note asks for.")
items = {i["id"]: i for i in v.load_items()}
one = lambda end: next(i for k, i in items.items() if k.endswith(end))
def case(group, i, notes=None, drop=()):
    chunks = copy.deepcopy(i["req"]["v6"]["chunks"])
    for old in drop:
        assert any(old in c["content"] for c in chunks), old
        for c in chunks:
            c["content"] = c["content"].replace(old, "")
    return {"group": group, "item": i, "chunks": chunks, "notes": list(i["req"]["v6"]["notes"]) if notes is None else notes}
cases = []
for end, make in (("id_03029", orch.ocr_note), ("id_00757", orch.ocr_note), ("id_01981", orch.table_note), ("mdg_b01_001", orch.table_note)):
    i = one(end); r = i["req"]["v6"]
    cases.append(case("P5 note", i, r["notes"] + [make(list(range(1, len(r["chunks"]) + 1)))]))
cases += [case("P5 plain", one(e)) for e in ("id_03029", "id_00757", "id_01981", "mdg_b01_001")]
cases += [case("P7", one("sup_009"), drop=("108,709",)), case("P7", one("b18_001"), drop=("279,354",)), case("P7", one("sup_006"), drop=("16,591",))]
runs = [(n, w) for n, c in enumerate(cases) for w in (("old", "new") * 2 if c["group"] == "P7" else ("new",))]; random.Random(25).shuffle(runs); key = {}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
v.settings.GENERATION_PROMPT = "v6"
for n, (c, w) in enumerate(runs, 1):
    c = cases[c]; i = c["item"]
    msgs = g.tool_messages(g.build_messages(g.build_context(c["chunks"]), i["question"], len({x["document_id"] for x in c["chunks"]}) > 1, c["notes"])); s = msgs[0]["content"]
    a, b = RULE_9 if c["group"] == "P7" else RULE_15
    assert s.count(a) == 1, a
    s = s.replace(a, b) if w == "new" else s
    (O / "items" / f"s{n:02d}.txt").write_text("===== SYSTEM =====\n" + s + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"s{n:02d}"] = {"id": i["id"], "group": c["group"], "side": w, "question": i["question"], "gold": i["gold"].get("answer"), "notes": c["notes"]}
(H / "key_four2.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(key), "runs of", len(cases), "cases")
(O / "tools.json").write_text(json.dumps(v.tools("v6"), indent=1), encoding="utf-8")
