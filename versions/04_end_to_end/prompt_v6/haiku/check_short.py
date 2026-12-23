"""Code check of the 350-question batch: python haiku/check350.py. Lists only what a person must look at."""
import json, re, sys
from collections import Counter
from pathlib import Path
H = Path(__file__).parent; O = Path(sys.argv[1])
K = json.loads((H / "key_short.json").read_text(encoding="utf8"))
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
val = lambda s: float(s.replace(",", ""))
seen = Counter()
for e, k in K.items():
    if k.get("fixed"): continue
    raw = (O / f"answers/{e}.md").read_text(encoding="utf8")
    user = (O / f"items/{e}.txt").read_text(encoding="utf8").split("===== USER =====", 1)[1]
    log = O / f"answers/{e}.tools.jsonl"
    tools = log.read_text(encoding="utf8") if log.exists() else ""
    out = []
    m = re.search(r"<answer_meta>(.*?)</answer_meta>", raw, re.S)
    if m:
        try: json.loads(m.group(1))
        except ValueError: out.append("META json hỏng")
        body = raw[:m.start()]
        if raw[m.end():].strip(): out.append("META có chữ phía sau")
    else:
        out.append("META thiếu thẻ"); body = re.sub(r"\n\{\"status\".*", "", raw, flags=re.S)
    if "```" in body: out.append("META rào ```")
    if re.search(r"^\W*(conclusion|kết luận|answer|summary)\W*(:|\*\*|$)", body, re.I | re.M): out.append("NHÃN")
    t = re.search(r"\b(calculator|the tool|tool|calculate\b|máy tính|công cụ)", body, re.I)
    if t: out.append("NÓI TỚI CÔNG CỤ: " + body[max(0, t.start()-40):t.end()+30].replace("\n", " "))
    if not tools: out.append("KHÔNG GỌI CÔNG CỤ")
    b = re.sub(r"\[\d+(?:\s*,\s*\d+)*\]", " ", body)
    src = {val(x) for x in NUM.findall(user)}
    res = [float(x) for x in re.findall(r'\\"value\\": (-?[\d.]+(?:e-?\d+)?)', tools)]
    def ok(s):
        v = val(s); d = len(s.split(".")[1]) if "." in s else 0
        if v in src or (v < 10 and not d): return True
        return any(abs(round(abs(r) * f, d) - v) < 1.01 * 10 ** -d for r in res for f in (1, 100, .001, 1000))
    miss = sorted({s for s in NUM.findall(b) if not ok(s)})
    if miss: out.append("SỐ LẠ " + " ".join(miss))
    seen.update(o.split(":")[0].split(" ")[0] + (" " + o.split(" ", 1)[1] if o.startswith("META") else "") for o in out)
    print(e, len(b.split()), "từ", "|", "; ".join(out) or "ok")
print(seen)
