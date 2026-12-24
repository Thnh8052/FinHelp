# prototype, no API: the calculation written by code from the calculator's record; the model's own calculation block taken out of the stored answer
import ast,json,re,random,sys,collections
UNIT=re.compile(r"_(USD|EUR|GBP|CAD)?_?(thousands?|th|k|millions?|mn|mm|m|billions?|bn|b)$",re.I)
OPS={"*":" × ","/":" ÷ ","-":" − ","+":" + "}
def nice(n): return UNIT.sub("",n).replace("_"," ")
HUNDRED=lambda n:isinstance(n,ast.Constant) and n.value==100
def unit(n,pct):
    """What the value of a formula is: "r" ratio, "g" growth as a fraction, "f" / "p" a percentage as a fraction / from 0 to 100, "df" / "dp" a difference of two of them, "dr" of two ratios, None an amount."""
    if isinstance(n,ast.UnaryOp): return unit(n.operand,pct)
    if isinstance(n,ast.Name): return pct.get(n.id)
    if not isinstance(n,ast.BinOp): return None
    l,r=unit(n.left,pct),unit(n.right,pct)
    if isinstance(n.op,ast.Mult):
        if HUNDRED(n.left): l,n=r,ast.BinOp(n.right,n.op,n.left)
        return {"r":"p","g":"p","f":"p","df":"dp","dr":"dp"}.get(l) if HUNDRED(n.right) else None
    if isinstance(n.op,ast.Div): return l if isinstance(n.right,ast.Constant) else "r"
    if isinstance(n.op,ast.Pow): return l
    if isinstance(n.op,ast.Sub) and isinstance(n.right,ast.Constant) and n.right.value==1 and l=="r": return "g"
    if l is None or l!=r: return "dp" if {l,r}=={"p","dp"} else None
    return {"r":"dr","f":"df","p":"dp"}.get(l,l) if isinstance(n.op,ast.Sub) else l
SHARED=re.compile(r"\s*\(((?:in )?(?:(?:thousands?|millions?|billions?)(?: of)? ?(?:USD|EUR|US dollars)?|(?:USD|EUR|US\$|\$)[ ,]*(?:thousands?|millions?|billions?|nghìn|triệu|tỷ)?|(?:nghìn|triệu|tỷ) (?:USD|EUR|đồng|VND)|%))\)$",re.I)
def line(t,vi=False):
    a=json.loads(t["arguments"]); e=re.sub(r"\s+"," ",a["expression"]); val={i["name"]:str(i["value"]) for i in a["inputs"]}; lab={i["name"]:(i.get("label") or nice(i["name"])).strip() for i in a["inputs"]}
    toks=re.findall(r"[^\W\d]\w*|\d[\d.]*|\*\*|[-+*/()]",e); names=[x for x in toks if x in val]
    if len(names)<2 and len(toks)<2: return None   # a figure on its own is no calculation
    try: u=unit(ast.parse(e.strip(),mode="eval").body,{n:"f" if "%" in val[n] else "p" for n in val if "%" in val[n] or re.search(r"\(%\)|, ?%$",lab[n])})
    except SyntaxError: u=None
    units={m[1] if (m:=SHARED.search(lab[n])) else "" for n in names}; same=units.pop() if len(units)==1 else ""
    if same: lab={n:SHARED.sub("",l) for n,l in lab.items()}
    def show(f):
        out=""
        for i,x in enumerate(toks):
            if x in OPS: out+=OPS[x] if i and toks[i-1] not in "(+-*/" else "−"
            elif x=="**": out+=" ^ "
            else: out+=f(x)
        return out
    short=lambda x:f"{float(x):,.2f}" if re.fullmatch(r"-?\d+\.\d{5,}",x) else x   # an earlier result, not a printed figure
    v=t["result"]["value"]; pp=" điểm phần trăm" if vi else " percentage points"
    if u in("p","f","g"): s=f"**{v*(1 if u=='p' else 100):,.2f}%**"
    elif u in("dp","df"): s=f"**{v*(1 if u=='dp' else 100):,.2f}{pp}**"
    else: s="**"+(f"{v:,.4f}" if abs(v)<100 else f"{v:,.2f}").rstrip("0").rstrip(".")+"**"+(f" ({same})" if same not in("","%") and u is None and not set(toks)&{"*","/","**"} else "")
    return show(lambda x:lab[x] if x in val else x), show(lambda x:short(val.get(x,x))), s
def block(r,vi=False):
    out,seen=[],set()
    for t in r["tool_trace"] or []:
        if t["name"]!="calculate" or "value" not in t["result"]: continue
        if not (got:=line(t,vi)): continue
        w,n,v=got
        if (n,v) in seen: continue
        seen.add((n,v)); out.append(f"- {w} = {n} = {v}")
    return out
LABEL=re.compile(r"^[\s*#]*(calculation|cách tính)",re.I)
def without_calc(t):
    out,on=[],False
    for l in t.split("\n"):
        if LABEL.match(l): on=True; continue
        if on:
            if not l.strip() or re.match(r"\s*([-*•]|\d+\.)\s",l) or (re.search(r"\s=\s",l) and not l.startswith("|") and "**" not in l): continue
            on=False
        out.append(l)
    return re.sub("\n{3,}","\n\n","\n".join(out)).strip()
num=re.compile(r"(?<![\w.,])\d[\d,]*(?:\.\d+)?")
def reps(t):
    c=collections.Counter(x.replace(",","") for x in num.findall(re.sub(r"\[\d+\]","",t))); return [k for k,n in c.items() if n>=3 and len(k.replace(".",""))>=3 and not re.fullmatch(r"(19|20)\d\d",k)]
if __name__=="__main__":
    R=[json.loads(l) for l in open("versions/04_end_to_end/prompt_v6/results/run2/v6/answers.jsonl",encoding="utf-8")]; R=[r for r in R if r["calls"]]
    b=sum(bool(reps(r["answer_shown"])) for r in R); c=sum(bool(reps(without_calc(r["answer_shown"]))) for r in R)
    W=lambda f: sorted(len(f(r).split()) for r in R)[len(R)//2]
    print("answers",len(R),"with a figure 3+ times: now",b,"| calculation taken out",c,"| words",W(lambda r:r["answer_shown"]),W(lambda r:without_calc(r["answer_shown"])))
    nocalc=[r for r in R if LABEL.search(r["answer_shown"]) or re.search(r"^[\s*#]*(calculation|cách tính)",r["answer_shown"],re.I|re.M)]
    print("model wrote a calculation",len(nocalc),"| no calculator record for it",sum(not block(r) for r in nocalc)); print("lines per block",sorted(collections.Counter(len(block(r)) for r in R).items()))
    # inputs of the block that then stand nowhere else in the answer or table
    lost=0
    for r in nocalc:
        t=without_calc(r["answer_shown"]); have=set(x.replace(",","") for x in num.findall(t))
        ins={x.replace(",","") for a in r["tool_trace"] or [] if a["name"]=="calculate" and "value" in a["result"] for i in json.loads(a["arguments"])["inputs"] for x in num.findall(str(i["value"]))}
        lost+=bool(ins-have)
    print("inputs seen only in the calculation",lost)
    for r in random.Random(int(sys.argv[1])).sample([x for x in nocalc if block(x)],int(sys.argv[2])):
        print("\n#####",r["id"][-9:],r["question"][:170]); print("--- model:",*[l for l in r["answer_shown"].split("\n") if LABEL.match(l)][:1]); print("--- code:",*block(r),sep="\n"); print("--- rest:\n"+without_calc(r["answer_shown"])[:900])
