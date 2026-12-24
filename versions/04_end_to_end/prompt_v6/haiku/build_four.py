"""Four wordings of prompt v6, old and new, on the questions of ../RULE_BON_CHO.md. 0 API calls.
python haiku/build_four.py <main folder> <isolated folder>"""
import copy, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
from app.modules.chat import orchestrator as orch
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
EDITS = [
    ("give just that answer, as a list or table when several items are asked for, and stop there.",
     "give a clear, direct answer to the question, as a list or table when several items are asked for. Add only a period match or what a note asks you to say."),
    ("answer for each and ask which one is meant.\n</answer>", "answer for each and ask which one is meant, unless a note already says which reports to answer for.\n</answer>"),
    ("when both are in the excerpts, otherwise the closing balance.",
     "when both are in the excerpts, otherwise the closing balance. When several sides are compared and one of them has only its closing balance, use the closing balance for all of them."),
    ("It does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again.",
     "It does not list the inputs or the steps again. If a figure is missing, it says in a few words what that leaves open, without explaining the gap again."),
]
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
cases += [case("P6 chosen", one(e)) for e in ("b08_011", "b02_012", "b14_009", "b20_009")]
for e in ("b08_011", "b16_010"):
    i = one(e); labels = "; ".join(dict.fromkeys(c["document_label"] for c in i["req"]["v6"]["chunks"]))
    cases.append(case("P6 ask", i, [v.input_policy.per_source_note(labels)]))
cases += [case("P7", one("sup_009"), drop=("108,709",)), case("P7", one("b18_001"), drop=("279,354",)), case("P7", one("sup_006"), drop=("16,591",))]
cases += [case("P1", one(e)) for e in ("b04_017", "b10_015", "sup_007", "sup_001", "id_00711", "b01_005")]
cases += [case("control", one(e)) for e in ("sup_004", "id_10499", "b13_001")]
runs = [(n, w) for n in range(len(cases)) for w in ("old", "new")]; random.Random(24).shuffle(runs); key = {}
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
v.settings.GENERATION_PROMPT = "v6"
for n, (c, w) in enumerate(runs, 1):
    c = cases[c]; i = c["item"]
    msgs = g.tool_messages(g.build_messages(g.build_context(c["chunks"]), i["question"], len({x["document_id"] for x in c["chunks"]}) > 1, c["notes"])); s = msgs[0]["content"]
    for a, b in EDITS:
        assert s.count(a) == 1, a
        s = s.replace(a, b) if w == "new" else s
    (O / "items" / f"r{n:02d}.txt").write_text("===== SYSTEM =====\n" + s + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"r{n:02d}"] = {"id": i["id"], "group": c["group"], "side": w, "question": i["question"], "gold": i["gold"].get("answer"), "notes": c["notes"]}
(H / "key_four.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); print(len(key), "runs of", len(cases), "cases")
(O / "tools.json").write_text(json.dumps(v.tools("v6"), indent=1), encoding="utf-8")
