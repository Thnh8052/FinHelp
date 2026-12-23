"""How much of each search is useful, from stored scores only (0 GPU).  lane_use.py <M> <S> <key350.json>
Useful = the chunk holds a gold evidence page (official rule item_hit). This is a floor: a chunk that repeats the figure on another page counts as not useful."""
import sys,json,pickle,hashlib
from pathlib import Path
from collections import Counter,defaultdict
M,S=Path(sys.argv[1]),Path(sys.argv[2]); sys.path[:0]=[str(M/"backend"),str(M/"versions")]
from _shared.datasets import load_audit_chunks, load_gold_v2
from _shared import metrics as X
from app.modules.retrieval.hybrid_search import windows
src=(S/"alloc_arms.py").read_text(encoding="utf8").split("def comp(r,ch):")[0].replace('open("alloc_trace.pkl"','open(sys.argv[2]+"/alloc_trace.pkl"').replace("sys.argv[1],encoding","sys.argv[3],encoding"); exec(src)
C=load_audit_chunks("st1024_chandra","heldout_50"); by={c["chunk_id"]:c for c in C}; store=X.GoldV2Store(C); gold={q["financebench_id"]:q for q in load_gold_v2()}
sha=lambda t:hashlib.sha1(t.encode()).hexdigest(); sc={}
for l in open(M/"versions/_shared/snapshots/qwen_scores_gold_v2.jsonl",encoding="utf8"): r=json.loads(l); sc[r["q"],r["h"]]=r["s"]
def qs(q,c):
    k=by[c]; ps=[k["text"]]+(windows(k["text"],200,150) if k.get("chunk_type")!="table" and (k.get("token_count") or 0)>600 else [])
    v=[sc.get((sha(q),sha(p))) for p in ps]; return None if v[0] is None else max(x for x in v if x is not None)
R=[r for r in rows if "page" in r and tr.get(r["id"]) and tr[r["id"]]["lanes"]]
memo={}
def hits(r,t,c):  # which gold items this one chunk covers
    k=(r["id"],c)
    if k not in memo: memo[k]=frozenset(i for i,x in enumerate(X.eval_gold_v2_question(gold[r["id"]],store,[c],t["lanes"],doc_to_company={})["page"]["items"]) if x["covered"])
    return memo[k]
ok0=None
def run(name,f):
    global ok0
    ok={};tk=n=0
    for r in R:
        t=tr[r["id"]]; c=f(t); tk+=sum(t["alloc"]["tokens"].get(x,0) for x in c); n+=len(c)
        cov=set().union(*[hits(r,t,x) for x in c]) if c else set(); it=r["page"]["items"]; p=[i for i,x in enumerate(it) if x["primary"]] or range(len(it)); ok[r["id"]]=set(p)<=cov
    ok0=ok0 or ok; print(f"{name:26} {sum(ok.values())}/{len(R)} +{sum(ok[q] and not ok0[q] for q in ok)}/-{sum(ok0[q] and not ok[q] for q in ok)} tokens {tk//len(R)} chunks {n/len(R):.1f}")
def alloc(t,rel=.2,k=None,qk=None):
    Q=t["lanes"][-1]["query"]; L=t["lanes"][:-1]; ks=[near(l["post"],l["qwen"],rel)[:(qk if l["query"]==Q and qk else k)] for l in L]
    return fill(rr(ks),t["alloc"]["tokens"],60,13000)
run("now (no all-report search)",lambda t:alloc(t))


LN=lambda t:[l for l in t["lanes"][:-1]]
def gap(l,lo,hi):
    p=l["post"][:hi+1]; q=l["qwen"]; s=[q.get(c,0) for c in p]
    if len(s)<=lo: return p
    i=max(range(lo-1,min(hi,len(s))-1),key=lambda i:s[i]-s[i+1]) if min(hi,len(s))-1>lo-1 else lo-1
    return p[:i+1]
def lane2(t,sk,qk):
    Q=t["lanes"][-1]["query"]; return fill(rr([near(l["post"],l["qwen"],.2)[:qk if l["query"]==Q else sk] for l in LN(t)]),t["alloc"]["tokens"],60,13000)
for a,b in ((6,2),(6,3),(6,4),(4,6),(3,6)): run(f"sub {a}, question {b}",lambda t:lane2(t,a,b))
def wt(t,w):  # sub-query searches get w turns before each turn of the question searches
    Q=t["lanes"][-1]["query"]; ks=[(near(l["post"],l["qwen"],.2),l["query"]==Q) for l in LN(t)]; o=[]; s=[list(k) for k,q in ks if not q]; q=[list(k) for k,z in ks if z]
    while any(s) or any(q):
        for _ in range(w):
            for k in s:
                if k: o.append(k.pop(0))
        for k in q:
            if k: o.append(k.pop(0))
    return fill(list(dict.fromkeys(o)),t["alloc"]["tokens"],60,13000)
for w in (2,3): run(f"sub-queries {w} turns per question turn",lambda t:wt(t,w))
for cap in (16000,20000): run(f"token ceiling {cap}",lambda t:fill(rr([near(l["post"],l["qwen"],.2) for l in LN(t)]),t["alloc"]["tokens"],60,cap))
