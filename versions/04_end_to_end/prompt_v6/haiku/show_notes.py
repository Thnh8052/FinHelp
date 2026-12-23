"""New answers (wrong notes removed) next to the stored ones, for grading by hand.  python show_notes.py <answers folder> <groups, e.g. AB> [first last]"""
import json, re, sys
from pathlib import Path
H = Path(__file__).resolve().parent; K = json.loads((H / "key_notes.json").read_text(encoding="utf-8")); A = Path(sys.argv[1])
cut = lambda t: re.sub(r"\n*<answer_meta>.*?</answer_meta>\s*", "", t, flags=re.S).strip()
rows = sorted((k["e"], n, k) for n, k in K.items() if k["group"] in sys.argv[2]); last = None
if len(sys.argv) > 3: rows = [r for r in rows if sys.argv[3] <= r[0] <= sys.argv[4]]
for e, n, k in rows:
    if e != last:
        o = cut((H / f"answers/full/{e}.md").read_text(encoding="utf-8"))
        print(f"\n######## {e} [{k['group']}] {k['question']}\nGOLD: {str(k['gold'])[:700]}\nREMOVED: {' '.join(k['removed'])[:330]}\n--- OLD ({len(o.split())} words) {o if k['group'] != 'C' else o[-330:]}"); last = e
    p = A / f"{n}.md"
    if not p.exists(): print(f"--- NEW {n}: not written yet"); continue
    raw = p.read_text(encoding="utf-8"); t = cut(raw)
    print(f"\n--- NEW {n} ({len(t.split())} words{'' if '<answer_meta>' in raw else ', NO META TAG'}{'' if (A / f'{n}.tools.jsonl').exists() else ', NO TOOL CALL'})\n{t}")
