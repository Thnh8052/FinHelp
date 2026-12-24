"""20 questions of ../RULE_CACH_TINH.md: the model writes no calculation. 0 API calls. python haiku/build_calc.py <main folder> <isolated folder>"""
import copy, json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
from proto_cach_tinh import block
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
R = [r for r in v._lines(H.parent / "results/run2/v6/answers.jsonl") if r["calls"] and block(r) and re.search(r"^[\s*#]*(calculation|cách tính)", r["answer_shown"], re.I | re.M)]
fb, mu = (sorted(r["id"] for r in R if r["id"].startswith("fin") == s) for s in (True, False))
rnd = random.Random(1224); picked = rnd.sample(fb, 7) + rnd.sample(mu, 8)
items = {i["id"]: i for i in v.load_items()}; vi = {x["e"]: x for x in json.loads((H / "key_vi.json").read_text(encoding="utf-8")).values()}
by_question = {i["question"]: i for i in items.values()}
cases = [(items[k], None) for k in picked] + [(by_question[vi[e]["english"]], vi[e]["question"]) for e in ("e270", "e271", "e284", "e285", "e296")]
rnd.shuffle(cases)
s = g.SYSTEM_V6; at = s.index('   - "Calculation" (the only part'); line = s[at:s.index("\n", at)]
SWAPS = [(line, "   - No calculation, formula or steps: they are shown under the answer, taken from `calculate`. If the measure has several definitions, say in a few words which one you used."),
         (', with "Cách tính" as the label of the calculation', "")]
tools = copy.deepcopy([v.calculator.FORM_TOOL, v.calculator.COMPARE_TOOL])
entry = tools[0]["function"]["parameters"]["properties"]["inputs"]["items"]
print("OLD:", line)
if "label" in sys.argv[3:]:  # round 2: the name stays as it is in the code, a second field is what the user reads
    entry["properties"]["label"] = {"type": "string", "description": "What the user reads for this figure: the line item in full words, in the question's language, with its period, e.g. Total debt, FY2031; add the company when there are several."}
    entry["required"].append("label")
else:
    entry["properties"]["name"]["description"] = "Line item in full words, in the question's language, then period and unit, joined by underscores, e.g. total_debt_FY2031_USDm; add the company when there are several. The user reads this name."
(O / "tools.json").write_text(json.dumps(tools, indent=1, ensure_ascii=False), encoding="utf-8")
v.settings.GENERATION_PROMPT, v.settings.CALC_FORM = "v6", True
key = {}
for n, (i, q) in enumerate(cases, 1):
    chunks = i["req"]["v6"]["chunks"]
    msgs = g.tool_messages(g.build_messages(g.build_context(chunks), q or i["question"], len({x["document_id"] for x in chunks}) > 1, i["req"]["v6"]["notes"])); t = msgs[0]["content"]
    for k, (a, b) in enumerate(SWAPS):
        assert t.count(a) == (1 if k == 0 or q else 0), (n, a)
        t = t.replace(a, b)
    (O / "items" / f"k{n:02d}.txt").write_text("===== SYSTEM =====\n" + t + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:]), encoding="utf-8", newline="\n")
    key[f"k{n:02d}"] = {"id": i["id"], "vi": bool(q), "question": q or i["question"], "gold": i["gold"].get("answer")}
(H / "key_calc.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
for k, x in key.items(): print(k, x["id"][-9:], "VI" if x["vi"] else "")
