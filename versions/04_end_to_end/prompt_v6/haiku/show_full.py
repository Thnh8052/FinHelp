"""Print stored v6 answers next to the gold, for grading by hand.  python show_full.py <key file> <first eNNN> <last eNNN>"""
import json,re,sys
from pathlib import Path
H=Path(__file__).resolve().parent; K=json.loads((H/sys.argv[1]).read_text(encoding="utf-8"))
cut=lambda t:re.sub(r"\n*<answer_meta>.*?</answer_meta>\s*","",t,flags=re.S).strip()
for e,k in K.items():
    if not sys.argv[2]<=e<=sys.argv[3]: continue
    print(f"######## {e} {k['id'][-12:]}\nQ: {k['question']}\nGOLD: {str(k['gold'])[:600]}")
    if k.get("fixed"): print("(ứng dụng tự trả lời)\n"); continue
    a=cut((H/f"answers/full/{e}.md").read_text(encoding="utf-8")); print(f"--- {len(a.split())} words\n{a}\n")
