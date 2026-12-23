"""Where to cut: production's fixed line vs the biggest score drop, on compact tables (0 GPU, 0 API; stored scores).  python si_h.py <main folder> <scratch with alloc_trace.pkl> <key350.json>
RULE, before the numbers (23/12/2026): a cut replaces production's 0.2 line only if it answers at least as many questions AND sends >= 10 % fewer tokens, or answers >= 2 more. Budget 13,000 as now."""
import sys,json,pickle
from pathlib import Path
import si_e as Z
from si_e import *
size={}
def comp(c):
    if c not in size: size[c]=n(compact(tx[c]["text"]))
    return size[c]
def rel(r,sc,x): return near(r,sc,x)
def drop(r,sc,k):
    s=[c for c in r if c in sc]; s.sort(key=lambda c:-sc[c])
    if len(s)<=k: return s or list(r)
    g=max(range(k,len(s)),key=lambda i: sc[s[i-1]]-sc[s[i]]); return s[:g]
arms={f"line {x}":(lambda r,sc,x=x: rel(r,sc,x)) for x in (0.0,0.1,0.2,0.3,0.4,0.5,0.6,0.7)}
arms|={f"biggest drop, keep >= {k}":(lambda r,sc,k=k: drop(r,sc,k)) for k in (1,2,3,4,5)}
R=[r for r in rows if "page" in r]; base=None
for tab,tokf in (("padded",None),("compact",comp)):
    for a,f in arms.items():
        ok={}; use=[]; cnt=[]
        for r in R:
            t=tr.get(r["id"])
            if not t or not t["lanes"]: ok[r["id"]]=r["page"]["comp"]; continue
            al=t["alloc"]; L=t["lanes"][:-1] or t["lanes"][:1]
            c,u=fill(rr([f(l["post"],l["qwen"]) if l["qwen"] else list(l["post"]) for l in L]),tokf or (lambda c: al["tokens"].get(c) or n(tx[c]["text"])),al["max_chunks"],al["max_tokens"])
            use.append(u); cnt.append(len(c)); ok[r["id"]]=X.eval_gold_v2_question(gold[r["id"]],store,c,t["lanes"],doc_to_company={})["page"]["comp"]
        if base is None or a=="line 0.2": base=ok if a=="line 0.2" else base
        s=f"{tab:8s} {a:26s} {sum(ok.values())}/{len(ok)}  tokens {round(sum(use)/len(use)):6d}  chunks {sum(cnt)/len(cnt):.1f}"
        print(s,flush=True)
