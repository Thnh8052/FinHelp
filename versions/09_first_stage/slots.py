"""RULE2.md part A.  GPU_URL=... python slots.py <main folder> score | python slots.py <main folder> report"""
import sys,json,re,pickle,asyncio
from pathlib import Path
H_=Path(__file__).resolve().parent; what_=sys.argv[2]; F=str(H_/"first_stage.py"); a_=sys.argv; sys.argv=[F,a_[1],"none"]; _f=__file__; __file__=F
exec(compile(open(F,encoding="utf-8").read().split('if what=="embed":')[0],F,"exec")); __file__=_f; sys.argv=a_
import tiktoken
from _shared.metrics import strict_hit_pages
E=tiktoken.get_encoding("cl100k_base"); size={}
s2=(H_/"multi_doc_select/si_e.py").read_text(encoding="utf-8"); exec("SEP=re.compile"+s2.split("SEP=re.compile")[1].split("def near")[0])
def cn(x,small=True):
    if (x,small) not in size: size[x,small]=len(E.encode(compact(C[x]["text"]) if small else C[x]["text"],disallowed_special=()))+25
    return size[x,small]
snap=M/"versions/_shared/snapshots"; pk=pickle.load(open(snap/"query_vectors_fb150.pkl","rb"))
def sets():
    yield "current sub-queries",Q,lanes()
    q2=[[g["question"]]+pk["sub"][g["financebench_id"]]["texts"] for g in G]; at={q:i for i,q in enumerate(pk["qids"])}
    flat=np.concatenate([np.vstack([pk["dense"][at[g["financebench_id"]]][None],pk["sub"][g["financebench_id"]]["dense"]]) for g in G]).astype(np.float32)
    D=np.load(EMB_AUDIT_DIR/"st1024_chandra"/"eval_84"/"dense.npy").astype(np.float32); D/=np.linalg.norm(D,axis=1,keepdims=True); flat=flat/np.linalg.norm(flat,axis=1,keepdims=True)
    by={}
    for i,c in enumerate(C): by.setdefault(nd(c["doc_id"]),[]).append(i)
    assert len(flat)==sum(map(len,q2)),(len(flat),sum(map(len,q2))); out=[];k=0
    for g,qs in zip(G,q2):
        ix=np.array(by[nd(g["doc_name"])]); s=D[ix]@flat[k:k+len(qs)].T; k+=len(qs)
        out.append([[int(ix[j]) for j in np.argsort(-s[:,l],kind="stable")[:200]] for l in range(len(qs))])
    yield "official sub-queries (30/11)",q2,out
def scores():
    s=cache(); f=O/"scores2.jsonl"
    if f.exists():
        for l in open(f,encoding="utf-8"): r=json.loads(l); s[(r["q"],r["h"])]=r["s"]
    return s
def need(q2,LL):
    d={}
    for q,L in zip(q2,LL):
        for x in rrf(L)[:20]: d[sha(q[0]),sha(C[x]["text"])]=(q[0],C[x]["text"])
        for t,o in zip(q[1:],L[1:]):
            for x in o[:10]: d[sha(t),sha(C[x]["text"])]=(t,C[x]["text"])
    return d
if what_=="count" or what_=="score":
    c=scores(); todo={}; old=[]
    for n_,q2,LL in sets():
        d=need(q2,LL); m={k:v for k,v in d.items() if k not in c}; todo|=m; old+=[(d[k],c[k]) for k in list(d) if k in c][:20]; print(n_,"pairs",len(d),"missing",len(m),flush=True)
    print("to score",len(todo),flush=True)
    if what_=="score":
        import gpu_scores; asyncio.run(gpu_scores.run(list(todo.values()),O/"scores2.jsonl",old))
if what_=="report":
    c=scores(); pg=[{int(e["evidence_page_num"])+1 for e in g["evidence"]} for g in G]
    def ok(i,sel):
        got=set()
        for x in sel: got|=set(strict_hit_pages(C[x],nd(G[i]["doc_name"]),pg[i]))
        return got>=pg[i]
    old_=cache(); L0=lanes(); seen={i for i,(q,L) in enumerate(zip(Q,L0)) if all((sha(t),sha(C[x]["text"])) in old_ for t,o in zip(q,L) for x in o[:10])}
    print("questions seen before the rule",len(seen))
    for n_,q2,LL in sets():
        miss=0
        def S(t,x):
            global miss
            v=c.get((sha(t),sha(C[x]["text"]))); miss+=v is None; return v or 0.0
        A={k:[] for k in("S6","S7","S8","A61","A52","A62")}
        for q,L in zip(q2,LL):
            p=rrf(L)[:20]; o=fuse(p,[S(q[0],x) for x in p]); sub=rr([fuse(l[:10],[S(t,x) for x in l[:10]]) for t,l in zip(q[1:],L[1:])],30) if len(L)>1 else []
            add=lambda b,n: b+[x for x in sub if x not in b][:n]
            for k,v in (("S6",o[:6]),("S7",o[:7]),("S8",o[:8]),("A61",add(o[:6],1)),("A52",add(o[:5],2)),("A62",add(o[:6],2))): A[k].append(v)
        today=sum(cn(x,False) for s in A["S6"] for x in s)/150
        print("\n##",n_,"| scores missing",miss,"| today's tokens (stored tables)",round(today))
        K={k:[ok(i,s) for i,s in enumerate(v)] for k,v in A.items()}
        for k in A:
            up=[i for i in range(150) if K[k][i] and not K["S6"][i]]; dn=[i for i in range(150) if K["S6"][i] and not K[k][i]]; new=[i for i in range(150) if i not in seen]
            print(f"{k:4} all {sum(K[k])}/150 +{len(up)}/-{len(dn)} | the {len(new)} not seen before {sum(K[k][i] for i in new)} +{sum(i in new for i in up)}/-{sum(i in new for i in dn)} | tokens {sum(cn(x) for s in A[k] for x in s)/150:.0f} | up",[G[i]["financebench_id"][-5:] for i in up],"down",[G[i]["financebench_id"][-5:] for i in dn])
