"""A measure that does not depend on the chunk size: how much of each evidence passage (its distinctive words / its numbers) is held by ALL the sent excerpts of its page together."""
import json, sys
import matrix as X
import lab
from _shared.datasets import load_fb150
M=lab.M; gold={g["financebench_id"]:g for g in load_fb150()}
big={c["chunk_id"]:c for c in M.load_audit_chunks("st1024_chandra","eval_84")}
small={c["chunk_id"]:c for c in map(json.loads,open(lab.V/"01_single_doc/v0_paper_baselines/work/chunks_BL1_fb_lc1024.jsonl",encoding="utf-8"))}
def cover(q,cs,nums):
    v=[]
    for e in q["evidence"]:
        p=str(int(e["evidence_page_num"])+1); need=X._words(e.get("evidence_text") or "")
        if nums: need={w for w in need if any(ch.isdigit() for ch in w)} or need
        got=set().union(*[X._words(c["text"]) for c in cs if p in c["page_tok"]]) if cs else set()
        hit=any(p in c["page_tok"] for c in cs)
        v.append(len(need&got)/len(need) if need else float(hit))
    return v
tags=sys.argv[1:] or sorted(p.stem[3:] for p in (X.HERE/"results").glob("fb_*.jsonl"))
print(f"{'':26} page30%  one chunk>=50%  union>=50%  >=80%  >=90% | numbers union >=50% >=80% >=90%  tokens")
for t in tags:
    R=X.load("fb_"+t); st=small if t.startswith("base") else big
    a=[cover(gold[i],[st[c] for c in r["chunks"]],False) for i,r in R.items()]; n=[cover(gold[i],[st[c] for c in r["chunks"]],True) for i,r in R.items()]
    f=lambda z,th:100*sum(min(v)>=th for v in z)/150
    r=list(R.values()); print(f"{t:26} {100*sum(x['comp'] for x in r)/150:6.2f}  {100*sum(x['comp_text'] for x in r)/150:6.2f}         {f(a,.5):6.2f}     {f(a,.8):6.2f} {f(a,.9):6.2f} | {f(n,.5):6.2f} {f(n,.8):6.2f} {f(n,.9):6.2f}   {sum(x['tokens'] for x in r)/150:.0f}")
