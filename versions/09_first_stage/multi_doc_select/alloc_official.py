import sys,json,re,pickle,io,contextlib
from pathlib import Path
M=Path(sys.argv[1]); S=Path(sys.argv[2]); sys.path[:0]=[str(M/"versions/02_multi_doc"),str(M/"versions")]
from _shared.datasets import load_audit_chunks, load_gold_v2
from _shared import metrics as X
src=(S/"alloc_arms.py").read_text(encoding="utf8").split("def comp(r,ch):")[0].replace('open("alloc_trace.pkl"','open(sys.argv[2]+"/alloc_trace.pkl"').replace("sys.argv[1],encoding","sys.argv[3],encoding"); exec(src)
C=load_audit_chunks("st1024_chandra","heldout_50"); store=X.GoldV2Store(C); gold={q["financebench_id"]:q for q in load_gold_v2()}
R=[r for r in rows if "page" in r]; sp={r["id"]:r["split"] for r in R}; sel={}; base=None
for a in "A0 A1 A2 A3 A4 A5 A6 A7".split():
    ok={};mx=0
    for r in R:
        t=tr.get(r["id"])
        if not t or not t["lanes"]: ok[r["id"]]=r["page"]["comp"]; continue
        c=arm(a,t); sel[a,r["id"]]=c; mx=max(mx,sum(t["alloc"]["tokens"].get(x,0) for x in c))
        ok[r["id"]]=X.eval_gold_v2_question(gold[r["id"]],store,c,t["lanes"],doc_to_company={})["page"]["comp"]
    if a=="A0": base=ok; print("A0 equals stored:",all(ok[r["id"]]==r["page"]["comp"] for r in R))
    up=[q for q in ok if ok[q] and not base[q]]; dn=[q for q in ok if base[q] and not ok[q]]
    print(a,sum(ok.values()),f"+{len(up)}/-{len(dn)}",[(name.get(q,q),sp[q]) for q in up],[(name.get(q,q),sp[q]) for q in dn],"max tok",mx)
tx={c["chunk_id"]:c for c in C}
for q in ("mdg_b07_005","mdg_b08_003"):
    t=tr[q]; tok=t["alloc"]["tokens"]; print("\n",name.get(q),gold[q]["question"],"searches",len(t["lanes"]),"used",sum(tok[c] for c in sel["A0",q]))
    print(" lanes",[ (l.get("query") or l.get("q") or "")[:70] for l in t["lanes"]], list(t["lanes"][0])[:12])
    for a in ("A1","A2","A3","A7"):
        for c in sel[a,q]:
            if c not in sel["A0",q]:
                print(" ",a,"adds",c,meta[c],tok.get(c),[ (i,l["post"].index(c)+1) for i,l in enumerate(t["lanes"]) if c in l["post"]][:9], [x.strip()[:110] for x in tx[c]["text"].split("\n") if re.search(r"[Dd]ividends paid|total assets|Total revenues|income before",x)][:3])
        print(" ",a,"drops",[c for c in sel["A0",q] if c not in sel[a,q]])
    print(" evidence items",[(i["doc"],i["page"],i["primary"],i["covered"],i["stage"]) for r in R if r["id"]==q for i in r["page"]["items"]])
