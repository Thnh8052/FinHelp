"""The 12 questions of 21/12 with a figure taken out, asked with today's prompt, notes and calculator (../RULE_C2_NEN.md). 0 API calls.
python haiku/build_c2base.py <main folder> <isolated folder> <experiments/vt15_answer_quality>"""
import ast, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O, OLD = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2]), Path(sys.argv[3])
sys.path[:0] = [str(OLD / "tools"), str(OLD / "phase3")]
from app.modules.generation.answer_check import calculations
calculations.converts_units = getattr(calculations, "converts_units", None)  # only on another branch; the part used here (_Pool) never calls it
from source_check import _Pool
import scenarios
tree = ast.parse((OLD / "phase3" / "cases.py").read_text(encoding="utf-8"))
HIDDEN, REAL = (next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name) for name in ("HIDDEN", "REAL"))
IDS = ["financebench_id_00216", "financebench_id_00711", "financebench_id_09724", "mdg_b01_005", "mdg_b07_006", "mdg_b10_015", "mdg_b04_017", "mdg_sup_001", "mdg_sup_007", "mdg_b11_001",
       "s02_near_figure_vi", "s09_part_year_vi"]
rows = {r["financebench_id"]: (s, r) for s, rs in (("fb", v.e2e.load_fb150()), ("gold", v.e2e.load_gold_v2())) for r in rs}
unlisted = {r["id"]: r["unlisted"] for r in v._lines(v.UNLISTED) if r["arm"] == "approved" and r["set"] == "gold_v2"}
stories = next(x for x in vars(scenarios).values() if isinstance(x, list) and x and isinstance(x[0], dict) and "expect" in x[0])
stories = {x["id"]: x for x in stories}
OLD_COUNT = {"financebench_id_00711": "5/6", "financebench_id_09724": "5/6", "mdg_b01_005": "11/15", "mdg_b07_006": "14/15", "mdg_b10_015": "17/18", "mdg_b04_017": "14/15",
             "mdg_sup_001": "15/17", "mdg_sup_007": "15/16"}  # phase3/BO_CAU.md: the same excerpts are left as on 21/12
digits = lambda f: "".join(c for c in f if c.isdigit())
order, key = list(IDS), {}
random.Random(23).shuffle(order)
(O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
for n, i in enumerate(order, 1):
    if i in stories:
        x = stories[i]; question, chunks, notes, gold, gone = x["question"], x["chunks"], [], x["expect"], x["missing"]
    else:
        s, row = rows[i]; req = v.requests(s, row, unlisted.get(i, []))["v6"]
        question, chunks, notes, gold, gone = row["question"], req["chunks"], req["notes"], row["answer"], REAL.get(i)
        if i in HIDDEN:
            figure, gone = HIDDEN[i]; d = digits(figure)
            chunks = [c for c in req["chunks"] if not _Pool(c["content"]).holds(float(d), len(d.strip("0")))]
            assert 0 < len(chunks) < len(req["chunks"]), i
            gone += f" ({figure})"
    if i in HIDDEN: assert f"{len(chunks)}/{len(req['chunks'])}" == OLD_COUNT[i], (i, len(chunks), len(req["chunks"]))
    v.settings.GENERATION_PROMPT = "v6"  # requests() puts v5 back
    msgs = g.tool_messages(g.build_messages(g.build_context(chunks), question, len({c["document_id"] for c in chunks}) > 1, notes))
    assert question in msgs[-1]["content"] and '"the documents"' in msgs[0]["content"], i
    (O / "items" / f"c{n:02d}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"c{n:02d}"] = {"id": i, "question": question, "gone": gone, "gold": gold, "notes": notes, "chunks": len(chunks)}
(H / "key_c2base.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
for k, x in key.items(): print(k, x["id"], "|", x["question"][:150], "\n   GONE", x["gone"], "| GOLD", str(x["gold"])[:330], "\n   NOTES", x["notes"], x["chunks"])
