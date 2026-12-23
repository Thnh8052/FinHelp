import json,sys,re
from pathlib import Path
H=Path.cwd(); K=json.loads((Path(__file__).resolve().parent/"key_rerun.json").read_text())
for q in sys.argv[2:]:
    for s,k in sorted(K.items(),key=lambda x:(x[1]["arm"]!="v6",x[1]["arm"],x[1]["run"])):
        if k["question"]!=q or (sys.argv[1]=="base")!=(k["arm"]=="v6"): continue
        a,l=H/f"answers/rerun/{s}.md",H/f"logs/rerun/{s}.md"
        print(f"\n######## {q} {k['arm']} run {k['run']} ({s})"); print(a.read_text(encoding="utf-8")[:1700] if a.exists() else "NO ANSWER"); print("--- log"); print(l.read_text(encoding="utf-8")[:1900] if l.exists() else "NO LOG")
