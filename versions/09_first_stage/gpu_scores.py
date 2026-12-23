"""Score (query, passage) pairs on the owner's GPU worker and keep them in out/<file>.jsonl. 0 API calls. Address from the environment only (GPU_URL).
python gpu_scores.py <main folder> single|multi"""
import asyncio,hashlib,json,os,sys,time
from pathlib import Path
import httpx
H=Path(__file__).resolve().parent; O=H/"out"; URL=os.environ["GPU_URL"].rstrip("/"); N=160
sha=lambda t:hashlib.sha1(t.encode("utf-8")).hexdigest()
def read(f):
    return {(r["q"],r["h"]):r["s"] for r in map(json.loads,open(f,encoding="utf-8"))} if Path(f).exists() else {}
async def run(todo,out,parity):
    async with httpx.AsyncClient(timeout=180) as c:
        async def ask(ps):
            for k in range(4):
                try:
                    r=await c.post(URL+"/rerank",json={"pairs":ps}); r.raise_for_status(); s=r.json()["scores"]; assert len(s)==len(ps); return s
                except (httpx.HTTPError,ValueError,KeyError,AssertionError) as e: print("retry",k,type(e).__name__,flush=True); await asyncio.sleep(5*(k+1))
            raise SystemExit("worker does not answer: stopped, scores so far are kept")
        if parity:
            s=await ask([p for p,_ in parity]); print("parity with stored scores, max difference",round(max(abs(a-b) for a,(_,b) in zip(s,parity)),4),flush=True)
        t=time.time(); todo=sorted(todo,key=lambda p:len(p[1]))
        with open(out,"a",encoding="utf-8") as f:
            for i in range(0,len(todo),N):
                b=todo[i:i+N]
                for p,s in zip(b,await ask(b)): f.write(json.dumps({"q":sha(p[0]),"h":sha(p[1]),"s":s})+"\n")
                f.flush(); print(min(i+N,len(todo)),"/",len(todo),round(time.time()-t),"s",flush=True)
