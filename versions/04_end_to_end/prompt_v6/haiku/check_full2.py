"""The second run of the 350 questions as a user would see it (../RULE_350_LAN_2.md): the application's own repairs, then a code check of each answer.
python haiku/check_full2.py <isolated folder> [first eNNN last eNNN]   prints the answers next to the gold; without a range only the counts and the flags."""
import json, os, re, secrets, sys
from collections import Counter
from pathlib import Path
H = Path(__file__).resolve().parent; O = Path(sys.argv[1])
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path.insert(0, str(H.parents[3] / "backend")); sys.stdout.reconfigure(encoding="utf-8")
from app.core.config import settings
settings.GENERATION_PROMPT = "v6"
from app.modules.generation import generator as g
from app.modules.generation.answer_check import policy, review
from app.modules.generation.answer_check.citations import cited_numbers, repoint
K = json.loads((H / "key_full2.json").read_text(encoding="utf-8")); seen, ids = Counter(), {}
NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?"); val = lambda s: float(s.replace(",", ""))
for e, k in K.items():
    f = O / "answers" / f"{e}.md"
    if k.get("fixed") or not f.exists(): continue
    raw = f.read_text(encoding="utf-8"); user = (O / "items" / f"{e}.txt").read_text(encoding="utf-8").split("===== USER =====", 1)[1]
    ex = [{"document_id": m[2], "content": m[3]} for m in re.finditer(r"--- Excerpt \[(\d+)\] \(Document: .*? \[(\S+?)\], Page: \S+\) ---(.*?)(?=--- Excerpt \[|\Z)", user, re.S)]
    log = O / "answers" / f"{e}.tools.jsonl"; tools = log.read_text(encoding="utf-8") if log.exists() else ""
    fixed = g.tagged(raw); clean = policy.clean(fixed, ex); moved = repoint(clean, ex); text, meta = g.split_answer(moved); out = []
    if g.META_OPEN not in raw: out.append("REPAIR tag" if meta["valid"] else "META none")
    if moved != clean: out.append("REPAIR citation")
    if '"status"' in text or "```" in text: out.append("MACHINE TEXT SHOWN")
    if not cited_numbers(text) and meta["status"] != "not_found": out.append("NO SOURCE")
    if any(p.hard for p in policy.check(moved, ex, "en")): out.append("BLOCKED " + str([p.name if hasattr(p, "name") else p for p in policy.check(moved, ex, "en")])[:200])
    if not tools: out.append("NO TOOL")
    if re.search(r"^\W*(conclusion|answer|summary)\W*(:|\*\*|$)", text, re.I | re.M): out.append("LABEL")
    if t := re.search(r"\b(calculator|the tool|excerpts?)\b", text, re.I): out.append("WORD " + text[max(0, t.start() - 40):t.end() + 30].replace("\n", " "))
    bold = Counter(x for x in re.findall(r"\*\*([^*\n]*\d[^*\n]*)\*\*", re.sub(r"^\|.*$", "", text, flags=re.M)))
    if any(n > 1 for n in bold.values()): out.append("BOLD TWICE " + "; ".join(b for b, n in bold.items() if n > 1)[:80])
    src = {val(x) for x in NUM.findall(user)}; res = [float(x) for x in re.findall(r'\\"value\\": (-?[\d.]+(?:e-?\d+)?)', tools)]
    def ok(s):
        v, d = val(s), len(s.split(".")[1]) if "." in s else 0
        return v in src or (v < 10 and not d) or any(abs(round(abs(r) * f, d) - v) < 1.01 * 10 ** -d for r in res for f in (1, 100, .001, 1000))
    odd = sorted({s for s in NUM.findall(re.sub(r"\[\d+\]", " ", text)) if not ok(s)})
    if odd: out.append("ODD " + " ".join(odd))
    for o in out: seen[o.split(" ")[0] + (" " + o.split(" ")[1] if o.split(" ")[0] in ("REPAIR", "BOLD", "MACHINE", "NO") else "")] += 1; ids.setdefault(o.split(" ")[0] + " " + (o.split(" ") + [""])[1] if o.split(" ")[0] in ("REPAIR", "NO", "MACHINE", "BOLD") else o.split(" ")[0], []).append(e)
    if len(sys.argv) > 3 and sys.argv[2] <= e <= sys.argv[3]:
        print(f"#### {e} {k['id'].replace('financebench_id_', 'fb')} [{meta['status']}] {'; '.join(out)}\nQ: {k['question']}\nGOLD: {str(k['gold'])[:420]}\n--- {len(text.split())}w\n{re.sub(r'[ -]{4,}', '--', text)}\n")
print(seen)
if len(sys.argv) < 4: print({n: v for n, v in ids.items() if n not in ("ODD",)})
