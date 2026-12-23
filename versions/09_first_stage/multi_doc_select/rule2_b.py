"""RULE2.md part B: sub-query searches of the multi-report path scored with "question + sub-query" (the question searches stay). Compact tables, same 13,000 tokens. 0 API.
python rule2_b.py <main folder> <scratch> <key350.json> count|score|report     (score needs GPU_URL; scores go to ../out/scores_b.jsonl)"""
import sys,os,asyncio
from pathlib import Path
H=Path(__file__).resolve().parent; what=sys.argv[4]
exec((H/"si_e.py").read_text(encoding="utf8").split('if __name__')[0])
sys.path[:0]=[str(H.parents[2]/"backend"),str(H.parent)]; os.environ.setdefault("GPU_URL","http://none")
from app.modules.retrieval.hybrid_search import allocate_planned,windows
from app.core.config import settings as s
import gpu_scores as G
OUT=G.O/"scores_b.jsonl"; got=G.read(OUT); sha=G.sha
def lanes(r):
    t=tr.get(r["id"]); return (t["lanes"][:-1] or t["lanes"]) if t and t["lanes"] else []
def wins(head):
    return {c:windows(tx[c]["text"],s.RERANK_WINDOW_WORDS,s.RERANK_WINDOW_STRIDE) for c in head[:s.RERANK_WINDOW_TOP_K] if tx[c]["chunk_type"]!="table" and tx[c]["token_count"]>s.RERANK_WINDOW_MIN_TOKENS} if s.RERANK_WINDOWS_ENABLED else {}
R=[r for r in rows if "page" in r]; todo={}
for r in R:
    Q=gold[r["id"]]["question"]
    for l in lanes(r):
        if l["query"]==Q: continue
        q=Q+"\n"+l["query"]; head=list(l["qwen"]); head=[c for c in l["head"] if c in l["qwen"]]; W=wins(head)
        for p in [tx[c]["text"] for c in head]+[w for v in W.values() for w in v]:
            k=(sha(q),sha(p))
            if k not in got: todo[k]=(q,p)
print("pairs still to score",len(todo),"| already",len(got),"| sub-query searches",sum(l["query"]!=gold[r["id"]]["question"] for r in R for l in lanes(r)))
if what=="score" and todo:
    old=[((l["query"],tx[c]["text"]),v) for r in R[:3] for l in lanes(r)[:2] for c,v in l["qwen"].items() if c not in wins(l["head"])][:40]
    asyncio.run(G.run(list(todo.values()),OUT,old)); got=G.read(OUT)
if what=="report":
    size={}; res={"B0":{},"B1":{}}; use={"B0":[],"B1":[]}; moved=[0,0]
    def comp(c):
        if c not in size: size[c]=n(compact(tx[c]["text"]))
        return size[c]
    for r in R:
        L=lanes(r); i=r["id"]
        if not L:
            for a in res: res[a][i]=r["page"]["comp"]
            continue
        al=tr[i]["alloc"]; Q=gold[i]["question"]; N=[]
        for l in L:
            if l["query"]==Q: N.append((l["post"],l["qwen"])); continue
            q=sha(Q+"\n"+l["query"]); head=[c for c in l["head"] if c in l["qwen"]]; W=wins(head)
            sc={c:max([got[(q,sha(tx[c]["text"]))]]+[got[(q,sha(w))] for w in W.get(c,[])]) for c in head}
            post=sorted(head,key=lambda c:-sc[c])+[c for c in l["pre"] if c not in sc]; N.append((post,sc)); moved[0]+=1; moved[1]+=post[0]!=l["post"][0]
        for a,F in (("B0",[(l["post"],l["qwen"]) for l in L]),("B1",N)):
            tok={c:comp(c) for p,_ in F for c in p if c in al["tokens"]}; c=allocate_planned(F,tok,al["max_chunks"],al["max_tokens"]); use[a].append(sum(tok[x] for x in c))
            res[a][i]=X.eval_gold_v2_question(gold[i],store,c,[],doc_to_company={})["page"]["comp"]
    b=res["B0"]
    for a in res: print(a,sum(res[a].values()),"/",len(R),"mean tokens",round(sum(use[a])/len(use[a])),"max",max(use[a]))
    print("B1 gains",[name.get(i,i) for i in b if res["B1"][i] and not b[i]],"loses",[name.get(i,i) for i in b if b[i] and not res["B1"][i]],"| searches whose first chunk changes",moved[1],"/",moved[0])
