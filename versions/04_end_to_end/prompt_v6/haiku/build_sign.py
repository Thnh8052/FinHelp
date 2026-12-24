"""12 runs of ../RULE_DAU_NGOAC.md, each starting right after the calculator's reply. 0 API calls. python haiku/build_sign.py <main folder> <isolated folder>"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
from sign_note import with_note
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
items = {i["id"]: i for i in v.load_items()}
one = lambda end: next(i for k, i in items.items() if k.endswith(end))
call = lambda expression, **values: json.dumps({"inputs": [{"name": n, "value": x} for n, x in values.items()], "expression": expression})
stored = {}
for line in open(H.parent / "results/run2/v6/answers.jsonl", encoding="utf-8"):
    r = json.loads(line); stored[r["id"]] = [t for t in r["tool_trace"] or [] if t["name"] == "calculate"]
real = lambda end: [next(t["arguments"] for t in stored[one(end)["id"]] if with_note(t["arguments"], {"value": 0}).get("check"))]
AMD = "What was AMD's net income for FY2022? Work it out from income before income taxes, the income tax line and the equity income line, and show the calculation."
cases = [("change", "id_03620", None, real("id_03620"), "9,068"),
         ("change", "id_04854", None, [call("ocf_FY2020_USDm - capex_FY2020_USDm", ocf_FY2020_USDm="3,676.2", capex_FY2020_USDm="(460.8)")], "3,215.4"),
         ("change", "id_00591", None, [call(f"(ocf_{y}_USDm - capex_{y}_USDm) / net_income_{y}_USDm * 100", **{f"ocf_{y}_USDm": a, f"capex_{y}_USDm": b, f"net_income_{y}_USDm": c})
                                      for y, a, b, c in (("FY2022", "7,838", "(442)", "4,756"), ("FY2021", "7,230", "(348)", "4,822"))], "155.5 / 142.7"),
         ("change", "b14_005", None, [call("(cfo_H1_2023_USDm - capex_H1_2023_USDm) - (cfo_H1_2022_USDm - capex_H1_2022_USDm)", cfo_H1_2023_USDm="570", capex_H1_2023_USDm="(770)", cfo_H1_2022_USDm="1,292", capex_H1_2022_USDm="(736)")], "-200 / 556"),
         ("keep", "id_01865", None, real("id_01865"), "-0.6%"),
         ("keep", "id_00917", AMD, [call("income_before_taxes_FY2022_USDm - income_tax_provision_FY2022_USDm + equity_income_FY2022_USDm", income_before_taxes_FY2022_USDm="1,184", income_tax_provision_FY2022_USDm="(122)", equity_income_FY2022_USDm="14")], "1,320")]
runs = [(c, w) for c in cases for w in ("old", "new")]; random.Random(26).shuffle(runs); key, new = {}, []
v.settings.GENERATION_PROMPT, v.settings.CALC_FORM = "v6", True
for n, ((group, end, question, calls, right), w) in enumerate(runs, 1):
    i, name = one(end), f"s{n:02d}"; chunks = i["req"]["v6"]["chunks"]
    msgs = g.tool_messages(g.build_messages(g.build_context(chunks), question or i["question"], len({x["document_id"] for x in chunks}) > 1, i["req"]["v6"]["notes"]))
    replies = [v._form(a)[0] for a in calls]; replies = [with_note(a, r) for a, r in zip(calls, replies)] if w == "new" else replies
    done = "\n".join(f"calculate({a})\n-> {json.dumps(r, ensure_ascii=False)}" for a, r in zip(calls, replies))
    (O / "items" / f"{name}.txt").write_text("===== SYSTEM =====\n" + msgs[0]["content"] + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:])
                                             + "\n\n===== YOUR FIRST TOOL CALLS AND THEIR REPLIES =====\n" + done, encoding="utf-8", newline="\n")
    key[name] = {"id": i["id"], "group": group, "side": w, "right": right, "replies": replies}; new += [name] * (w == "new")
(H / "key_sign.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8"); (O / "tool_items.txt").write_text("\n".join(new))
(O / "tools.json").write_text(json.dumps(v.tools("v6"), indent=1), encoding="utf-8")
for k, x in key.items(): print(k, x["id"][-9:], x["side"], [r.get("value") for r in x["replies"]], ["check" in r for r in x["replies"]])
