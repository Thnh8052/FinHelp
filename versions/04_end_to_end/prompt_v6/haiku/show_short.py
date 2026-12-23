"""Print the short-prompt answers next to the stored v6 answers and the gold, for grading by hand.  python show_short.py <isolated folder> <first> <last>"""
import json,re,sys
from pathlib import Path
H=Path(__file__).resolve().parent; O=Path(sys.argv[1]); K=json.loads((H/"key_short.json").read_text(encoding="utf-8"))
cut=lambda t:re.sub(r"\n*<answer_meta>.*?</answer_meta>\s*","\n<META ok>\n",t,flags=re.S).strip()
for p,k in list(K.items())[int(sys.argv[2])-1:int(sys.argv[3])]:
    a=(O/f"answers/{p}.md").read_text(encoding="utf-8"); b=(H/f"answers/full/{k['q']}.md").read_text(encoding="utf-8")
    t=O/f"answers/{p}.tools.jsonl"; calls=len(t.read_text(encoding="utf-8").splitlines()) if t.exists() else 0
    print(f"######## {p} = {k['q']} [{k['group']}] {k['id'][-12:]} calls {calls}\nQ: {k['question']}\nGOLD: {str(k['gold'])[:700]}\n--- SHORT ({len(cut(a).split())} words)\n{cut(a)}\n--- V6 ({len(cut(b).split())} words)\n{cut(b)[:1100]}\n")
