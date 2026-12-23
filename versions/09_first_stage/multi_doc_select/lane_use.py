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
kinds={"sub":defaultdict(Counter),"q":defaultdict(Counter)}; first=defaultdict(Counter); rel=Counter(); nl=Counter(); keptn=Counter(); uniq=Counter(); sent=Counter(); known=Counter()
for r in R:
    t=tr[r["id"]]; Q=t["lanes"][-1]["query"]; L=t["lanes"][:-1]; ks=[near(l["post"],l["qwen"],.2) for l in L]; chosen=set(arm("A1",t))
    kind=["q" if l["query"]==Q else "sub" for l in L]
    for i,(l,k,kd) in enumerate(zip(L,ks,kind)):
        nl[kd]+=1; keptn[kd]+=len(k); fr=None
        for j,c in enumerate(k,1):
            h=hits(r,t,c); b=min(j,9); kinds[kd][b]["n"]+=1; kinds[kd][b]["use"]+=bool(h); kinds[kd][b]["sent"]+=c in chosen; kinds[kd][b]["use_sent"]+=bool(h) and c in chosen
            if h and fr is None: fr=j
            if h and not any(c in x for m,x in enumerate(ks) if m!=i): uniq[kd]+=1
            if kd=="sub":
                v=qs(Q,c); g="?" if v is None else "<.05" if v<.05 else "<.2" if v<.2 else "<.5" if v<.5 else ">=.5"
                rel[g,bool(h)]+=1; known[("top1-2" if j<=2 else "3+"),g]+=1
        first[kd][fr if fr is None or fr<=6 else "7+"]+=1
    for c in chosen: sent[bool(hits(r,t,c))]+=1
print("questions",len(R),"searches",dict(nl),"kept per search",{k:round(keptn[k]/nl[k],1) for k in nl},"useful only there",dict(uniq))
for kd in kinds:
    print(kd,"rank: kept / useful % / sent % / useful among sent %"); 
    for b in sorted(kinds[kd]): v=kinds[kd][b]; print("  ",b if b<9 else "9+",v["n"],round(100*v["use"]/v["n"]),round(100*v["sent"]/v["n"]),round(100*v["use_sent"]/max(1,v["sent"])))
    print("   first useful rank",sorted(first[kd].items(),key=lambda x:str(x[0])))
print("chunks sent: useful",sent[True],"of",sum(sent.values()),"=",round(100*sent[True]/sum(sent.values()),1),"%")
print("sub-query kept chunks by QUESTION score, (group, useful): n",sorted(rel.items(),key=str)); print("by rank",sorted(known.items(),key=str))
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
for k in (1,2,3,4,5,6): run(f"top {k} of each search",lambda t:alloc(t,k=k))
for x in (.5,.7,.9): run(f"threshold {x}",lambda t:alloc(t,rel=x))
