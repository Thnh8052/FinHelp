"""Count, on the same 40 questions, presentation faults of the short prompt against v6.  python stats_short.py <isolated folder>"""
import json,re,sys
from pathlib import Path
H=Path(__file__).resolve().parent; O=Path(sys.argv[1]); K=json.loads((H/"key_short.json").read_text(encoding="utf-8"))
body=lambda t:re.split(r"<answer_meta>|```answer_meta|\n\{\"status\"",t)[0]
LAB=re.compile(r"^\W*(conclusion|kết luận|answer|summary|in short)\W*(:|\*\*|$)",re.I|re.M)
VER=re.compile(r"usually read|is usually|healthy|strong(er)? (result|one|market)|weak level|được xem là|đáng kể|light capital|favou?rable",re.I)
rows={"short":[],"v6":[]}
for p,k in K.items():
    for name,f in (("short",O/f"answers/{p}.md"),("v6",H/f"answers/full/{k['q']}.md")):
        t=f.read_text(encoding="utf-8"); b=body(t); tail=re.split(r"</answer_meta>",t)
        rows[name].append((p,k["group"],len(b.split()),bool(LAB.search(b)),bool(VER.search(b)),"<answer_meta>" not in t,bool(len(tail)>1 and tail[1].strip())))
for n,r in rows.items():
    print(n,"mean words",round(sum(x[2] for x in r)/40),"median",sorted(x[2] for x in r)[20],"| label",sum(x[3] for x in r),"| level comment",sum(x[4] for x in r),"| no tag",sum(x[5] for x in r),"| text after tag",[x[0] for x in r if x[6]])
    print("   label:",[x[0] for x in r if x[3]]); print("   level:",[x[0] for x in r if x[4]])
c=lambda p,d:sum(1 for _ in open(d,encoding="utf-8")) if d.exists() else 0
print("calls short",[c(p,O/f"answers/{p}.tools.jsonl") for p in K]); print("calls v6   ",[c(p,H/f"answers/full/{k['q']}.tools.jsonl") for p,k in K.items()])
full=[f for f in (H/"answers/full").glob("e*.md")]
print("v6 all",len(full),"text after tag",[f.stem for f in full if len(s:=f.read_text(encoding='utf-8').split("</answer_meta>"))>1 and s[1].strip()][:10],"rule text shown",[f.stem for f in full if "needed figure or period is missing;" in f.read_text(encoding='utf-8')])
