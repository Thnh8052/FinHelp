"""What a "search deeper" click would send for one question, replayed from the stored vectors and reranker scores with production's own order. 0 calls."""
import sys,json,pickle,hashlib
import numpy as np
sys.stdout.reconfigure(encoding="utf-8"); M=sys.argv[1]; V=M+"/versions"
sha=lambda t: hashlib.sha1(t.encode("utf-8")).hexdigest()
C=[json.loads(l) for l in open(V+"/_data/outputs/chunking_audit/st1024_chandra/chunks_eval_84.jsonl",encoding="utf-8")]
D=np.load(V+"/_data/outputs/embedding/audit_2026-11-25/st1024_chandra/eval_84/dense.npy",mmap_mode="r")
P=pickle.load(open(V+"/_shared/snapshots/query_vectors_fb150.pkl","rb"))
S={(r["q"],r["h"]):r["s"] for r in map(json.loads,open(V+"/_shared/snapshots/qwen_scores_fb150.jsonl",encoding="utf-8"))}
gold={json.loads(l)["financebench_id"]:json.loads(l) for l in open(sys.argv[2],encoding="utf-8")} if len(sys.argv)>2 else {}
assert len(C)==D.shape[0]
off={json.loads(l)["id"]:json.loads(l) for l in open(V+"/01_single_doc/v3_chandra_final/results/per_question_R3f.jsonl",encoding="utf-8")}
ans=[json.loads(l) for l in open(M+"/.claude/worktrees/eval-baselines/versions/04_end_to_end/results/single_tag/answers.jsonl",encoding="utf-8")]
Q={a["id"]:a["question"] for a in ans}
txt=lambda c:c.get("content") or c.get("text")
by={}
for i,c in enumerate(C): by.setdefault(c["doc"],[]).append(i)
def first(qid):
    idx=np.array(by[off[qid]["doc_name"]]); sub=np.asarray(D[idx]); qi=P["qids"].index(qid); vecs=[P["dense"][qi]]+list(P["sub"][qid]["dense"])
    sc={}
    for v,w in zip(vecs,[2.0]+[1.0]*3):
        for r,li in enumerate(np.argsort(-(sub@v),kind="stable")[:200]): sc[int(idx[li])]=sc.get(int(idx[li]),0)+w/(60+r)
    return [c for c,_ in sorted(sc.items(),key=lambda x:-x[1])]
miss=0
def fuse(qid,pool,fill):
    global miss
    s=[]
    for c in pool:
        v=S.get((sha(Q[qid]),sha(txt(C[c]))));
        if v is None: miss+=1; v=fill
        s.append(v)
    rk=np.empty(len(pool)); rk[np.argsort(-np.array(s),kind="stable")]=np.arange(len(pool))
    f=1/(60+np.arange(len(pool)))+1/(60+rk); return [pool[i] for i in np.argsort(-f,kind="stable")],s
def run(qid,show=False):
    global miss
    order=first(qid); top,_=fuse(qid,order[:20],0); sent=top[:6]
    same=[C[c]["chunk_id"] for c in sent]==off[qid]["top_chunk_ids"]
    ev=set(off[qid]["ev_pages"]); rest=[c for c in order if c not in sent]
    have=lambda cs: {p for c in cs for p in C[c]["pages"]}
    out=[]
    for fill in (0.0,1.0):  # a newcomer without a stored score: the worst and the best it could get
        miss=0; new,_=fuse(qid,rest[:20],fill); out.append((ev<=have(sent+new[:6]),bool(ev&have(new[:6])),miss,new))
    if show:
        print(qid,"first six as stored:",same,"| pages",[C[c]["pages"] for c in top[:9]])
        for (full,_,m,new),fill in zip(out,("unscored newcomers last","unscored newcomers first")): print("  after the click,",fill,f"({m} without a score):",[(C[c]["chunk_id"][-4:],C[c]["pages"]) for c in new[:6]],"tokens",sum(C[c]["tokens"] for c in sent+new[:6]))
    return same,ev<=have(sent),out[0][0],out[1][0]
run("financebench_id_01865",True)
R={q:run(q) for q in off}
print("replay equals the stored first six:",sum(r[0] for r in R.values()),"of",len(R)); short=[q for q,r in R.items() if not r[1]]
print("questions whose evidence pages were not all sent:",len(short),"| complete after a click, worst case:",sum(R[q][2] for q in short),"best case:",sum(R[q][3] for q in short))
g={json.loads(l)["id"]:json.loads(l) for l in open(M+"/.claude/worktrees/eval-baselines/versions/04_end_to_end/results/single_tag/judge_luna.jsonl",encoding="utf-8")}; st={a["id"]:a["status"] for a in ans}
bad=[q for q in short if g[q]["grade"]!="correct"]; print("of them answered wrong:",len(bad),"| rescued (worst case):",[q[-5:] for q in bad if R[q][2]],"| status shown:",[(q[-5:],st[q]) for q in bad])
