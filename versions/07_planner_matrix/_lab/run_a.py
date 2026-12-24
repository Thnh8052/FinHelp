"""Part A, development questions only until the code is frozen:  python run_a.py dev|test A0 A1 A2 A3"""
import sys
import lab
import parts

split, ids = sys.argv[1], None
ids = [i for i, q in parts.GOLD.items() if q["provenance"]["split"] == split and q.get("required_docs")]
base = lab.load("P")
for cfg in sys.argv[2:]:
    if cfg == "A3":
        r = lab.load(f"A2_{split}")
        plans = {i: parts.a3(i, r[i]) for i in ids}
    else:
        plans = {i: getattr(parts, cfg.lower())(i) for i in ids}
    rows = lab.run(f"{cfg}_{split}", plans, ids=ids)
    lab.compare(rows, base, f"{cfg} vs P")
    if cfg != "A1" and (lab.WORK / f"A1_{split}.jsonl").exists():
        lab.compare(rows, lab.load(f"A1_{split}"), f"{cfg} vs A1")
