import json,sys
from pathlib import Path
H=Path(__file__).parent; R=[json.loads(l) for l in open(H/"results.jsonl",encoding="utf8")]
sys.path.insert(0,str(H.parents[1]))
from _shared.datasets import load_gold_v2,load_fb150
G={r["financebench_id"]:r for r in load_gold_v2()+load_fb150()}
for r in R:
    print("\n##",r["test"],r["config"],r["id"],r["rep"],"| calls",r.get("calls"),"sec",r.get("seconds") or (r["first"]["seconds"],r["old"]["seconds"],r["new"]["seconds"]),"usd",round(r["cost_usd"],4),"use",r.get("usage"))
    print("Q:",r["question"][:220]); print("GOLD:",str(G[r["id"]]["answer"])[:330])
    print("TOOLS:"," | ".join((json.loads(a).get("expression") or "cmp "+str([x.get("value") for x in json.loads(a).get("items",[])]))+" -> "+str(x.get("value",x.get("error",x.get("highest")))) for _,a,x in r["trace"])[:900])
    if r["test"]=="T1" : print("per call",r["per_call"])
    if "old_text" in r and "DSML" in r["old_text"]: print("OLD LEAK:",r["old_text"][:160].replace("\n"," "))
    t=r["text"].split("<answer_meta>"); print("NEW:", (t[0][:250]+" ... "+t[0][-350:]).replace("\n"," "))
