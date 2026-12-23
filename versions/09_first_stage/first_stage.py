"""First-stage variants of the single-document path (RULE.md). 0 API calls.  python first_stage.py <main folder> embed|score|report"""
import hashlib, json, os, sys, time
from pathlib import Path
import numpy as np
M=Path(sys.argv[1]); what=sys.argv[2]; H=Path(__file__).resolve().parent; O=H/"out"
sys.path[:0]=[str(M/"versions"),str(M/"versions"/"01_single_doc"),str(M/"backend")]
os.environ["HF_HUB_OFFLINE"]="1"
VT=M/".claude/worktrees/eval-baselines/versions/05_latency/vt03_decomposer_thinking/results"
from _shared.datasets import load_fb150, load_audit_chunks, EMB_AUDIT_DIR, nd
G=load_fb150(); C=load_audit_chunks("st1024_chandra","eval_84")
SUB=json.loads((VT/"subq_off.json").read_text(encoding="utf-8"))["items"]
Q=[[g["question"]]+SUB[g["financebench_id"]]["queries"][:3] for g in G]
sha=lambda t:hashlib.sha1(t.encode("utf-8")).hexdigest()
def lanes():
    E=np.load(EMB_AUDIT_DIR/"st1024_chandra"/"eval_84"/"dense.npy").astype(np.float32); E/=np.linalg.norm(E,axis=1,keepdims=True)
    v=np.load(O/"qvec.npy"); by={}
    for i,c in enumerate(C): by.setdefault(nd(c["doc_id"]),[]).append(i)
    out=[];k=0
    for g,qs in zip(G,Q):
        ix=np.array(by[nd(g["doc_name"])]); s=E[ix]@v[k:k+len(qs)].T; k+=len(qs)
        out.append([[int(ix[j]) for j in np.argsort(-s[:,l],kind="stable")[:200]] for l in range(len(qs))])
    return out
def rrf(L,w0=2.0):
    s={}
    for l,o in enumerate(L):
        for r,c in enumerate(o): s[c]=s.get(c,0)+(w0 if l==0 else 1.0)/(60+r)
    return [c for c,_ in sorted(s.items(),key=lambda x:-x[1])]
def rr(L,n):
    out=[]
    for r in range(max(map(len,L))):
        for o in L:
            if r<len(o) and o[r] not in out: out.append(o[r])
            if len(out)==n: return out
    return out
def fuse(p,s):
    s=np.array(s); rk=np.empty(len(p)); rk[np.argsort(-s,kind="stable")]=np.arange(len(p))
    return [p[i] for i in np.argsort(-(1/(60+np.arange(len(p)))+1/(60+rk)),kind="stable")]
def pairs(LL):
    need={}
    for q,L in zip(Q,LL):
        for c in rrf(L)[:40]+rr(L,20): need[(sha(q[0]),sha(C[c]["text"]))]=(q[0],C[c]["text"])
        for t,o in zip(q,L):
            for c in o[:10]: need[(sha(t),sha(C[c]["text"]))]=(t,C[c]["text"])
    return need
def cache():
    s={}
    for f in (M/"versions/_shared/snapshots/qwen_scores_fb150.jsonl",O/"scores.jsonl"):
        if f.exists():
            for l in open(f,encoding="utf-8"): r=json.loads(l); s[(r["q"],r["h"])]=r["s"]
    return s
if what=="embed":
    import torch
    from transformers import AutoModel, AutoTokenizer
    p=str(M/"backend/storage/models/bge-m3-fp16"); tok=AutoTokenizer.from_pretrained(p,local_files_only=True); m=AutoModel.from_pretrained(p,local_files_only=True).half().cuda().eval()
    flat=[t for q in Q for t in q]; out=[]
    with torch.no_grad():
        for i in range(0,len(flat),16):
            h=m(**tok(flat[i:i+16],padding=True,truncation=True,max_length=512,return_tensors="pt").to("cuda")).last_hidden_state[:,0]
            out.append(torch.nn.functional.normalize(h.float(),dim=-1).cpu().numpy())
    np.save(O/"qvec.npy",np.concatenate(out)); LL=lanes(); print("queries",len(flat))
    pg=[{int(e["evidence_page_num"])+1 for e in g["evidence"]} for g in G]
    from _shared.metrics import strict_hit_pages
    def ok(i,sel): 
        got=set()
        for c in sel: got|=set(strict_hit_pages(C[c],nd(G[i]["doc_name"]),pg[i]))
        return got>=pg[i]
    arms={"P0 20":[rrf(L)[:20] for L in LL],"P1 30":[rrf(L)[:30] for L in LL],"P1 40":[rrf(L)[:40] for L in LL],"P1 60":[rrf(L)[:60] for L in LL],"P2 w=1":[rrf(L,1.0)[:20] for L in LL],"P3 rr 20":[rr(L,20) for L in LL],"(P3 rr 40)":[rr(L,40) for L in LL]}
    b=[ok(i,s) for i,s in enumerate(arms["P0 20"])]
    for a,S in arms.items():
        k=[ok(i,s) for i,s in enumerate(S)]; print(f"{a:12} {sum(k)}/150  +{sum(x and not y for x,y in zip(k,b))} -{sum(y and not x for x,y in zip(k,b))}")
    c=cache(); n=pairs(LL); print("pairs",len(n),"to score",sum(k not in c for k in n))
if what=="score":
    from app.modules.retrieval.reranker import QwenRerankerService as R
    from app.core.config import settings
    c=cache(); n=pairs(lanes()); todo=[k for k in n if k not in c]
    old=[k for k in n if k in c][:24]; par=R._score_pairs([n[k] for k in old]) if old else []
    if old: print("parity with stored scores, max difference",max(abs(a-c[k]) for a,k in zip(par,old)),flush=True)
    t=time.time()
    with open(O/"scores.jsonl","a",encoding="utf-8") as f:
        for i in range(0,len(todo),64):
            ks=todo[i:i+64]
            for k,s in zip(ks,R._score_pairs([n[k] for k in ks])): f.write(json.dumps({"q":k[0],"h":k[1],"s":s})+"\n")
            f.flush()
            if i%640==0: print(i+64,len(todo),round(time.time()-t),flush=True)
if what=="report":
    from _shared.metrics import strict_hit_pages
    c=cache(); LL=lanes(); miss=0
    def sc(t,x):
        global miss
        s=c.get((sha(t),sha(C[x]["text"])))
        if s is None: miss+=1; return 0.0
        return s
    pg=[{int(e["evidence_page_num"])+1 for e in g["evidence"]} for g in G]
    def ok(i,sel):
        got=set()
        for x in sel: got|=set(strict_hit_pages(C[x],nd(G[i]["doc_name"]),pg[i]))
        return got>=pg[i]
    A={k:[] for k in("F0","F1","F3","F4","F5")}
    for q,L in zip(Q,LL):
        p=rrf(L); one=lambda P:fuse(P,[sc(q[0],x) for x in P])[:6]
        own=[fuse(o[:10],[sc(t,x) for x in o[:10]]) for t,o in zip(q,L)]
        A["F0"].append(one(p[:20])); A["F1"].append(one(p[:40])); A["F3"].append(one(rr(L,20)))
        A["F4"].append(rr(own,6))
        A["F5"].append((own[0][:3]+[x for x in rr(own[1:],9) if x not in own[0][:3]])[:6])
    K={a:[ok(i,s) for i,s in enumerate(S)] for a,S in A.items()}
    for a in K:
        up=[i for i in range(150) if K[a][i] and not K["F0"][i]]; dn=[i for i in range(150) if K["F0"][i] and not K[a][i]]
        print(a,sum(K[a]),f"+{len(up)} -{len(dn)}","up",[G[i]["financebench_id"][-5:] for i in up],"down",[G[i]["financebench_id"][-5:] for i in dn])
    print("missing scores",miss)
if what=="depth":
    from _shared.metrics import strict_hit_pages
    c=cache(); LL=lanes(); pg=[{int(e["evidence_page_num"])+1 for e in g["evidence"]} for g in G]
    def ok(i,sel):
        got=set()
        for x in sel: got|=set(strict_hit_pages(C[x],nd(G[i]["doc_name"]),pg[i]))
        return got>=pg[i]
    base=None
    for n in (20,6,10,12,15,30,40):
        pool=[];fin=[];miss=0
        for i,(q,L) in enumerate(zip(Q,LL)):
            p=rrf(L)[:n]; s=[c.get((sha(q[0]),sha(C[x]["text"]))) for x in p]; miss+=s.count(None)
            pool.append(ok(i,p)); fin.append(ok(i,fuse(p,[0.0 if v is None else v for v in s])[:6]))
        base=base or fin
        up=[G[i]["financebench_id"][-5:] for i in range(150) if fin[i] and not base[i]]; dn=[G[i]["financebench_id"][-5:] for i in range(150) if base[i] and not fin[i]]
        print(f"pool {n:3}: in pool {sum(pool)}/150 | in the 6 sent {sum(fin)}/150 vs 20: +{len(up)} {up} -{len(dn)} {dn} | scores not ready {miss}")
