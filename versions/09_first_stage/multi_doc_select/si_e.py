"""Same 13,000-token budget, tables written without column padding (0 GPU, 0 API; stored scores).  python si_e.py <main folder> <scratch with alloc_trace.pkl> <key350.json>
RULE, written before the numbers (23/12/2026): the text of every cell stays; only the spaces that pad cells and the dashes of the separator row go.
E0 = production without the all-report search, counted on the stored text (must give 170/187). E1 = the same selection, counted on the compact text.
Worth proposing only if E1 gains >= 3 questions and loses <= 1. E2 = E0's own chunks, only their size on compact text (what we save if nothing is added)."""
import sys,json,re,pickle,time
from pathlib import Path
import tiktoken
M=Path(sys.argv[1]); S=Path(sys.argv[2]); sys.path[:0]=[str(M/"versions/02_multi_doc"),str(M/"versions")]
from _shared.datasets import load_audit_chunks, load_gold_v2
from _shared import metrics as X
D=pickle.load(open(S/"alloc_trace.pkl","rb")); tr,rows=D["trace"],D["rows"]; name={v["id"]:n for n,v in json.load(open(sys.argv[3],encoding="utf8")).items()}
C=load_audit_chunks("st1024_chandra","heldout_50"); tx={c["chunk_id"]:c for c in C}; store=X.GoldV2Store(C); gold={q["financebench_id"]:q for q in load_gold_v2()}
E=tiktoken.get_encoding("cl100k_base"); n=lambda s: len(E.encode(s,disallowed_special=()))+25
SEP=re.compile(r"^:?-{3,}:?$")
def compact(t):
    out=[]
    for l in t.split("\n"):
        s=l.strip()
        if s.startswith("|") and s.endswith("|") and len(s)>1:
            cells=[c.strip() for c in s[1:-1].split("|")]
            l="|"+"|".join(re.sub(r"-{3,}","---",c) if SEP.match(c) else c for c in cells)+"|"
        out.append(l)
    return "\n".join(out)
def near(r,sc,rel):
    k=[c for c in r if c in sc and sc[c]>=rel*max(sc.values())] if sc else list(r)
    return k or r[:1]
def rr(L):
    out,seen=[],set()
    for d in range(max(map(len,L),default=0)):
        for r in L:
            if d<len(r) and r[d] not in seen: seen.add(r[d]); out.append(r[d])
    return out
def fill(o,tok,mc,mt):
    out,u=[],0
    for c in o:
        if len(out)>=mc or (out and u+tok(c)>mt): break
        out.append(c); u+=tok(c)
    return out,u
if __name__=="__main__":
    size={}
    def comp(c):
        if c not in size: size[c]=n(compact(tx[c]["text"]))
        return size[c]
    R=[r for r in rows if "page" in r]; res={"E0":{},"E1":{}}; use={"E0":[],"E1":[],"E2":[]}; cnt={"E0":[],"E1":[]}; more=[]; bad=0
    for r in R:
        t=tr.get(r["id"])
        if not t or not t["lanes"]:
            for a in res: res[a][r["id"]]=r["page"]["comp"]
            continue
        al,st=t["alloc"],t["settings"]; k=[near(l["post"],l["qwen"],st["rel"]) for l in t["lanes"]][:-1] or [near(t["lanes"][0]["post"],t["lanes"][0]["qwen"],st["rel"])]
        o=rr(k); full=lambda c: al["tokens"].get(c,0)
        bad+=any(al["tokens"].get(c)!=n(tx[c]["text"]) for c in o[:5] if c in al["tokens"])
        for a,tok in (("E0",full),("E1",comp)):
            c,u=fill(o,tok,al["max_chunks"],al["max_tokens"]); use[a].append(u); cnt[a].append(len(c))
            res[a][r["id"]]=X.eval_gold_v2_question(gold[r["id"]],store,c,t["lanes"],doc_to_company={})["page"]["comp"]
            if a=="E0": use["E2"].append(sum(map(comp,c)))
    q=res["E0"]; up=[i for i in q if res["E1"][i] and not q[i]]; dn=[i for i in q if q[i] and not res["E1"][i]]
    print("token counts that differ from the stored ones:",bad); m=lambda v: round(sum(v)/len(v))
    print("E0",sum(q.values()),"E1",sum(res["E1"].values()),f"+{len(up)}/-{len(dn)}",[name.get(i,i) for i in up],[name.get(i,i) for i in dn])
    print("mean tokens E0",m(use["E0"]),"E1",m(use["E1"]),"| E0's chunks on compact text",m(use["E2"]),"| chunks per question",m(cnt["E0"]),m(cnt["E1"]),"max tokens",max(use["E1"]))
    print("questions at the budget (stopped by tokens): saving",round(100*(1-sum(use["E2"])/sum(use["E0"])),1),"%")
