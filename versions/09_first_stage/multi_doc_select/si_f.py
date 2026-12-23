"""si_e.py checked with the backend's own allocate_planned, plus the table filter TK-17 on gold v2 (stored scores; 0 GPU, 0 API).
python si_f.py <main folder> <scratch> <key350.json>. Same bar: worth proposing at >= +3 and <= -1; TK-17 only has to lose nothing (its gain is time)."""
import sys,re,os
from pathlib import Path
H=Path(__file__).resolve().parent; exec((H/"si_e.py").read_text(encoding="utf8").split('if __name__')[0])
sys.path.insert(0,str(H.parents[2]/"backend"))
from app.modules.retrieval.hybrid_search import allocate_planned
import app; print("backend:",Path(app.__file__ or list(app.__path__)[0]).parent)
FS=re.compile(r"balance sheet|statements? of (income|operations|earnings|cash|financial|comprehensive|profit)|income statement|cash flow statement|statements? of \w+ (income|earnings|operations)",re.I)
R=[r for r in rows if "page" in r]; T={}; size={}
def comp(c):
    if c not in size: size[c]=n(compact(tx[c]["text"]))
    return size[c]
arms=("stored","compact","stored+filter","compact+filter"); res={a:{} for a in arms}; use={a:[] for a in arms}; pairs=[0,0]; ns=0
print("lane keys",list(next(iter(tr.values()))["lanes"][0].keys()))
for r in R:
    t=tr.get(r["id"])
    if not t or not t["lanes"]:
        for a in arms: res[a][r["id"]]=r["page"]["comp"]
        continue
    al=t["alloc"]; L=[(l["post"],l["qwen"],l.get("query") or l.get("q") or "") for l in t["lanes"]]; L=L[:-1] or L
    F=[]
    for post,sc,q in L:
        f=(post,sc)
        if FS.search(q) and q!=gold[r["id"]]["question"]:
            ns+=1; keep=[c for c in post if c not in sc or tx[c]["chunk_type"]=="table" or tx[c]["has_tbl"]]; keep=[c for c in keep if c in sc] or post[:1]; f=(keep,{c:sc[c] for c in keep if c in sc})
        F.append(f); pairs[0]+=len(sc); pairs[1]+=len(f[1])
    for a in arms:
        ids={c for p,_ in F for c in p}|{c for p,_,_ in L for c in p}
        tok={c:(comp(c) if a.startswith("compact") else al["tokens"].get(c) or n(tx[c]["text"])) for c in ids if c in al["tokens"] or a.startswith("compact")}
        c=allocate_planned(F if a.endswith("filter") else [(p,s) for p,s,_ in L],tok,al["max_chunks"],al["max_tokens"]); use[a].append(sum(tok.get(x,0) for x in c))
        res[a][r["id"]]=X.eval_gold_v2_question(gold[r["id"]],store,c,t["lanes"],doc_to_company={})["page"]["comp"]
b=res["stored"]
for a in arms:
    up=[i for i in b if res[a][i] and not b[i]]; dn=[i for i in b if b[i] and not res[a][i]]
    print(f"{a:16} {sum(res[a].values())}/{len(R)} +{len(up)}/-{len(dn)}",[name.get(i,i) for i in up],[name.get(i,i) for i in dn],"mean tokens",round(sum(use[a])/len(use[a])),"max",max(use[a]))
print("searches naming a statement",ns,"| scored pairs per question",round(pairs[0]/len(R),1),"->",round(pairs[1]/len(R),1),f"({100*(pairs[1]/pairs[0]-1):.1f} %)")
