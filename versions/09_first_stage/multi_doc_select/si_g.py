"""Does writing tables without padding hurt FAULTY tables? (0 GPU, 0 API, stored chunks).  python si_g.py <main folder>
RULE, before the numbers (23/12/2026): safe only if (1) every cell keeps its text and its column number, also in tables whose rows have unequal cell counts;
(2) lines outside pipe tables are unchanged; (3) count the kinds of faulty tables, since for them the padding might be the only alignment cue."""
import sys,re
from pathlib import Path
from collections import Counter
M=Path(sys.argv[1]); sys.path[:0]=[str(M/"versions/02_multi_doc"),str(M/"versions")]
from _shared.datasets import load_audit_chunks
SEP=re.compile(r"^:?-{3,}:?$")
def is_row(l): s=l.strip(); return s.startswith("|") and s.endswith("|") and len(s)>1
def cells(l): return [c.strip() for c in l.strip()[1:-1].split("|")]
def compact(t):
    return "\n".join("|"+"|".join(re.sub(r"-{3,}","---",c) if SEP.match(c) else c for c in cells(l))+"|" if is_row(l) else l for l in t.split("\n"))
C=load_audit_chunks("st1024_chandra","heldout_50"); k=Counter(); ex={}
for c in C:
    a=c["text"].split("\n"); b=compact(c["text"]).split("\n"); assert len(a)==len(b)
    k["chunks"]+=1; run=[]
    for x,y in zip(a+[""],b+[""]):
        if is_row(x):
            k["rows"]+=1; cx,cy=cells(x),cells(y)
            norm=lambda L:[("---" if SEP.match(z) else z) for z in L]
            k["cell text or place changed"]+= norm(cx)!=norm(cy)
            k["inner spaces >=2 inside a cell"]+=any(re.search(r"\S {2,}\S",z) for z in cx)
            run.append(cx)
        else:
            k["other line changed"]+= x!=y
            if run:
                k["tables"]+=1; n={len(r) for r in run}
                body=[r for r in run if not all(SEP.match(z) for z in r if z)]
                f=[]
                if len(n)>1: f.append("rows with unequal cell counts")
                if not any(all(SEP.match(z) for z in r) for r in run): f.append("no separator row (cut table or odd)")
                if body and not any(body[0]): f.append("empty header row")
                if any(len(re.findall(r"\d[\d,.]{2,}",z))>=2 for r in body for z in r[1:]): f.append("two numbers in one cell")
                if len(n)==1 and body and n=={1}: f.append("one column")
                for q in f: k["FAULT "+q]+=1; ex.setdefault(q,(c["chunk_id"],run[:4]))
                k["tables with a fault"]+=bool(f)
                run=[]
            if re.search(r"\d[\d,.]*\s{3,}[\d(]",x): k["space-aligned number lines outside pipes (untouched)"]+=1
for a,b in k.items(): print(f"{b:8d}  {a}")
for q,(i,r) in ex.items(): print("\n#",q,i); [print("  ",str(x)[:220]) for x in r]
