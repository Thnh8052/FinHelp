import json,sys,pickle,hashlib,os
import numpy as np
V,M=sys.argv[1:]
import torch
from transformers import AutoTokenizer,AutoModel
p=[d for d in (M+"/backend/storage/models/bge-m3-fp16",) if os.path.exists(d)]
p=p[0] if p else "BAAI/bge-m3"
os.environ["HF_HUB_OFFLINE"]="1"
tok=AutoTokenizer.from_pretrained(p,local_files_only=True); mod=AutoModel.from_pretrained(p,local_files_only=True).float().eval()
def emb(t):
    with torch.no_grad():
        o=mod(**tok(t,padding=True,truncation=True,max_length=1280,return_tensors="pt")).last_hidden_state[:,0]
    return torch.nn.functional.normalize(o,dim=-1).numpy()
B=M+"/versions/_data/outputs/"
C=[json.loads(l) for l in open(B+"chunking_audit/st1024_chandra/chunks_eval_84.jsonl",encoding='utf8')]
E=np.load(B+"embedding/audit_2026-11-25/st1024_chandra/eval_84/dense.npy").astype(np.float32); E/=np.linalg.norm(E,axis=1,keepdims=True)
D=V+"/05_latency/vt03_decomposer_thinking/results/"
off=json.load(open(D+"subq_off.json",encoding='utf8'))["items"]
R={r['id']:r for r in map(json.loads,open(D+"per_question_off.jsonl",encoding='utf8'))}
sc={}
for f in (V+"/_shared/snapshots/qwen_scores_fb150.jsonl",M+"/versions/_data/outputs/retrieval_audit/cache/fb150_qwen_scores.jsonl"):
    if os.path.exists(f):
        for l in open(f,encoding='utf8'): r=json.loads(l); sc[(r['q'],r['h'])]=r['s']
sha=lambda t:hashlib.sha1(t.encode()).hexdigest()
import glob
Q={}
for f in glob.glob(M+"/versions/_data/**/financebench*.jsonl",recursive=True):
    for l in open(f,encoding='utf8'):
        r=json.loads(l)
        if 'financebench_id' in r: Q[r['financebench_id']]=r['question']
T=dict(e044=('00540',[192]),e060=('00216',[83]),e127=('04103',[58,23,60]),e142=('01107',[268]),e159=('01290',[8,10,14]),e194=('01865',[38]),e229=('00735',[26]),e234=('01911',[19]))
print('question key sample',list(sc)[0][0][:60])
for e,(n,want) in T.items():
    i='financebench_id_'+n;q=Q[i];r=R[i]
    vs=emb([q]+off[i]['queries'][:3]); ix=[j for j,c in enumerate(C) if c['doc']==r['doc_name']]; X=E[ix]
    cand={}; lane=[]
    for v,w in zip(vs,[2.,1.,1.,1.]):
        o=np.argsort(-(X@v),kind='stable'); lane.append({ix[l]:k+1 for k,l in enumerate(o)})
        for k,l in enumerate(o[:200]): cand[ix[l]]=cand.get(ix[l],0)+w/(60+k)
    order=[a for a,_ in sorted(cand.items(),key=lambda x:-x[1])]
    pool=order[:20]; S=[sc.get((q,sha(C[a]['text']))) for a in pool]
    if None in S: S2=[sc.get((sha(q),sha(C[a]['text']))) for a in pool]; S=S2 if S2.count(None)<S.count(None) else S
    miss=S.count(None); arr=np.array([-9 if s is None else s for s in S]); rk=np.empty(20); rk[np.argsort(-arr,kind='stable')]=range(20)
    fuse=1/(60+np.arange(20))+1/(60+rk); fin=[pool[k] for k in np.argsort(-fuse,kind='stable')]+order[20:]
    same=[C[a]['chunk_id'] for a in fin[:6]]==r['top_chunk_ids']
    print(f"\n{e} {r['doc_name']} chunks {len(ix)} | top6 same as stored: {same} | set same {set(C[a]['chunk_id'] for a in fin[:6])==set(r['top_chunk_ids'])} | missing scores {miss} | stored first gold rank {r['std_first_rank']}")
    for w in want:
        cid=f"{r['doc_name']}_chk_{w:04d}"; a=next(j for j in ix if C[j]['chunk_id']==cid)
        k=order.index(a)+1 if a in order else None
        print('  ',cid[-8:],'p',C[a]['pages'],'tok',C[a]['tokens'],'| rank per query (question, sub1-3)',[l[a] for l in lane],'| first stage',k,'| reranker',(int(rk[k-1])+1,round(S[k-1],3) if S[k-1] is not None else None) if k and k<=20 else 'not in the 20','| final',fin.index(a)+1 if a in fin else None)
    print('   sent:',[(C[a]['chunk_id'][-8:],C[a]['pages'],order.index(a)+1,(round(sc.get((q,sha(C[a]['text'])),-9),3))) for a in fin[:6]])
