import pickle,json,sys
from collections import defaultdict
D=pickle.load(open("alloc_trace.pkl","rb")); tr,rows,meta=D["trace"],D["rows"],D["meta"]
K=json.load(open(sys.argv[1],encoding="utf8")); name={v["id"]:n for n,v in K.items()}
def near(r,sc,rel):
    k=[c for c in r if c in sc and sc[c]>=rel*max(sc.values())] if sc else list(r)
    return k or r[:1]
def rr(L):
    out,seen=[],set()
    for d in range(max(map(len,L),default=0)):
        for r in L:
            if d<len(r) and r[d] not in seen: seen.add(r[d]); out.append(r[d])
    return out
def rr_next(L):
    out,seen,p=[],set(),[0]*len(L)
    while True:
        moved=False
        for i,r in enumerate(L):
            while p[i]<len(r) and r[p[i]] in seen: p[i]+=1
            if p[i]<len(r): seen.add(r[p[i]]); out.append(r[p[i]]); p[i]+=1; moved=True
        if not moved: return out
def best(lanes):
    b={}
    for r,sc in lanes:
        for c in r:
            if c in sc: b[c]=max(sc[c],b.get(c,-1))
    return b
def fill(order,tok,mc,mt,skip=False):
    out,u=[],0
    for c in order:
        if len(out)>=mc: break
        if out and u+tok.get(c,0)>mt:
            if skip: continue
            break
        out.append(c); u+=tok.get(c,0)
    return out
def arm(a,t):
    al,st=t["alloc"],t["settings"]; lanes=[(l["post"],l["qwen"]) for l in t["lanes"]]
    k=[near(r,sc,st["rel"]) for r,sc in lanes]; k[-1]=k[-1][:st["keep"]]
    F=lambda o,skip=False: fill(o,al["tokens"],al["max_chunks"],al["max_tokens"],skip)
    if a=="A0": return F(rr(k))
    if a=="A1": return F(rr(k[:-1] or k))
    if a=="A2": return F(rr(k),True)
    if a=="A3": return F(rr(k[:-1] or k),True)
    if a=="A4": return F(rr_next(k))
    if a=="A5": return F(rr_next(k[:-1] or k))
    b=best(lanes); kept={c for x in k for c in x}; o=sorted(kept,key=lambda c:-b.get(c,-1))
    if a=="A6": return F(o)
    if a=="A7":
        g=defaultdict(list)
        for c in o: g[meta[c][0]].append(c)
        return F(rr(list(g.values())))
def comp(r,ch):
    it=r["page"]["items"]; p=[x for x in it if x["primary"]] or it
    return all(any(meta[c][0]==x["doc"] and x["page"] in meta[c][1] for c in ch) for x in p)
R=[r for r in rows if "page" in r]; T=lambda r:tr.get(r["id"])
base={}
for a in "A0 A1 A2 A3 A4 A5 A6 A7".split():
    ok={};n=tk=0
    for r in R:
        t=T(r)
        if not t or not t["lanes"]: ok[r["id"]]=r["page"]["comp"]; continue
        c=arm(a,t); n+=len(c); tk+=sum(t["alloc"]["tokens"].get(x,0) for x in c)
        if a=="A0": assert c==t["chosen"],r["id"]
        ok[r["id"]]=comp(r,c) if a!="A0" else r["page"]["comp"]
        if a=="A0" and comp(r,c)!=r["page"]["comp"]: print("page rule differs",r["id"])
    if a=="A0": base=ok
    s={r["id"]:r["split"] for r in R}
    up=[q for q in ok if ok[q] and not base[q]]; dn=[q for q in ok if base[q] and not ok[q]]
    print(a,sum(ok.values()),"/",len(ok),f"+{len(up)}/-{len(dn)}",[(name.get(q,q),s[q]) for q in up],[(name.get(q,q),s[q]) for q in dn],"tok",tk//len(R),"chunks",round(n/len(R),1))
print("missed today",[(name.get(q,q),q) for q in base if not base[q]])
# searches per kind + whole-search pairs only it asked
w=[]
for r in R:
    t=T(r)
    if t and t["lanes"]:
        k=[near(l["post"],l["qwen"],t["settings"]["rel"]) for l in t["lanes"]]; k[-1]=k[-1][:3]
        others={c for x in k[:-1] for c in x}; w.append((sum(c in others for c in k[-1]),len(k[-1]),sum(c in {y for l in t["lanes"][:-1] for y in l["qwen"]} for c in t["lanes"][-1]["qwen"]),len(t["lanes"][-1]["qwen"]),len(t["lanes"])))
print("whole search: kept chunks already found by another search",sum(x[0] for x in w),"/",sum(x[1] for x in w),"| scored chunks also in another",sum(x[2] for x in w),"/",sum(x[3] for x in w),"| searches per question",sum(x[4] for x in w)/len(w))
