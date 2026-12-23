"""Free check of stricter warning signs for a catalog line: is the end date printed? is the company name on the first pages?  catalog_signs.py <M>"""
import sys,json,re,datetime
from pathlib import Path
from collections import defaultdict
M=Path(sys.argv[1]); sys.path[:0]=[str(M/"backend"),str(M/"versions")]
from _shared.datasets import load_audit_chunks
_norm=lambda s:" ".join(re.findall(r"[A-Za-z0-9]+",(s or "").lower()))  # same as catalog._norm
pages=defaultdict(lambda:defaultdict(str)); C=load_audit_chunks("st1024_chandra","heldout_50"); c0=C[0]; print({k:str(v)[:50] for k,v in c0.items()})
for c in C:
    pages[c["doc_id"]][int(c["page_num"])]+=" "+c["text"]
R=[json.loads(l) for l in open(M/"versions/_data/outputs/cache/multi_doc_planner/catalog_heldout50.jsonl",encoding="utf8")]
def dates(iso):
    d=datetime.date.fromisoformat(iso); m,b=d.strftime("%B"),d.strftime("%b"); return [f"{m} {d.day} {d.year}",f"{d.day} {m} {d.year}",f"{b} {d.day} {d.year}",f"{d.month} {d.day} {d.year}",f"{d.day:02d} {d.month:02d} {d.year}",f"{d.day} tháng {d.month} năm {d.year}"]
miss=0
for r in R:
    P=pages.get(r["doc"])
    if not P: miss+=1; continue
    m=r["meta"]; full=_norm(" ".join(P.values())); first=_norm(" ".join(P[k] for k in sorted(P)[:3])); n=_norm(m["company_name"]); core=" ".join(w for w in n.split() if w not in "inc corp corporation company co ltd plc incorporated the com group holdings and".split())
    s=[]
    if m["period_end"] and not any(_norm(x) in full for x in dates(m["period_end"])): s.append("END DATE not printed")
    if n not in first: s.append("full name not on first 3 pages"+("" if core and core in first else ", core name neither"))
    if s: print(r["doc"],m["company_name"],m["period_end"],s)
print("checked",len(R)-miss,"no text",miss)
