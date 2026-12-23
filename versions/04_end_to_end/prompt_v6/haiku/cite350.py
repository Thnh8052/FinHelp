"""For every figure printed right before its citation(s) [n], is the figure in excerpt n? Read-only."""
import json, re
from pathlib import Path
H = Path(__file__).parent
K = json.loads((H / "key350.json").read_text("utf-8"))
NUM = r"\d[\d,]*\.?\d*"
tot = bad = 0
for e, k in K.items():
    p = H / f"answers/full/{e}.md"
    if k.get("fixed") or not p.exists():
        continue
    a = re.split(r"<answer_meta>|\n\{\"status", p.read_text("utf-8"))[0]
    item = (H / f"items/full/{e}.txt").read_text("utf-8")
    parts = re.split(r"--- Excerpt \[(\d+)\]", item)
    ex = {}
    for n, t in zip(parts[1::2], parts[2::2]):
        ex[n] = ex.get(n, "") + t.replace(",", "")
    for m in re.finditer(rf"({NUM})[^\d\[\]|\n]{{0,25}}((?:\s*\[\d+\],?)+)", a):
        x = m.group(1).replace(",", "").rstrip(".")
        ns = re.findall(r"\d+", m.group(2))
        tot += 1
        forms = {x, x.rstrip("0").rstrip(".") if "." in x else x}
        if not any(re.search(rf"(?<![\d.]){re.escape(f)}(?!\d)", ex.get(n, "")) for f in forms for n in ns):
            bad += 1
            has = [n for n, t in ex.items() if re.search(rf"(?<![\d.]){re.escape(x)}(?!\d)", t)]
            print(e, "|", m.group(0).strip()[:70], "| found in", has[:6])
print("figures with a citation:", tot, "not in the cited excerpt:", bad)
