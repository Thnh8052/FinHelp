"""Figures the calculator was given that the excerpts and the question do not print (nor an earlier result, nor a rescaled printed figure). 0 API calls."""
import json, re
from pathlib import Path
H = Path(__file__).resolve().parent
item = {x["id"]: H / "haiku/items/full2" / f"{e}.txt" for e, x in json.loads((H / "haiku/key_full2.json").read_text(encoding="utf-8")).items()}
item |= {f"{e}:{x['id']}": H / "haiku/items/c2base" / f"{e}.txt" for e, x in json.loads((H / "haiku/key_c2base.json").read_text(encoding="utf-8")).items()}
num = lambda t: re.findall(r"\d[\d,]*(?:\.\d+)?", t)
core = lambda n: n.replace(",", "").replace(".", "").strip("0")
for arm in ("v6_now", "v6_form"):
    out = []
    for r in map(json.loads, open(H / "results/c2" / f"{arm}.jsonl", encoding="utf-8")):
        printed, results = {core(n) for n in num(item[r["id"]].read_text(encoding="utf-8").split("===== USER =====", 1)[1])}, []
        for t in r["tool_trace"]:
            a = json.loads(t["arguments"])
            if t["name"] == "calculate":
                text = " ".join(str(x.get("value")) for x in a["inputs"]) + " " + re.sub(r"[A-Za-z_]\w*", " ", a["expression"]) if "inputs" in a else a["expression"]
                odd = [n for n in num(text) if len(core(n)) >= 3 and core(n) not in printed and not any(abs(float(n.replace(",", "")) - abs(v)) <= max(.06, abs(v) * 1e-3) for v in results)]
                out += [(r["id"], n) for n in odd if n not in ("365",)]
                v = t["result"].get("value")
                results += [float(v), float(v) * 100] if isinstance(v, (int, float)) else []
    print(arm, len({i for i, _ in out}), "questions", out)
