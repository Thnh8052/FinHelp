import sys,glob,json,re
from concurrent.futures import ThreadPoolExecutor
BAD=re.compile(r'key350|key_recheck|key\.json|HAIKU_THU|RULE_|grade|gold|sweep|check\.py',re.I)
def one(f):
    t=open(f,encoding='utf8').read(); h=t[:8000]
    first=json.loads(t.split('\n',1)[0]); c0=first.get('message',{}).get('content'); p=c0 if isinstance(c0,str) else json.dumps(c0)
    hit=[];key=False;others=[]
    m=re.search(r'\b([erst]\d{2,3})\b',p); me=m.group(1) if m else None
    for l in t.split('\n'):
        if not l.strip(): continue
        c=(json.loads(l).get('message') or {}).get('content')
        for b in c if isinstance(c,list) else []:
            if b.get('type')=='tool_use' and b['name'] in('Bash','Read','Grep','Glob','PowerShell'):
                x=json.dumps(b['input']).split('<<')[0]
                if BAD.search(x): hit.append(x[-260:])
                for o in re.findall(r'(?:answers|items)[/\\]+\w+[/\\]+(\w\d+)\.',x):
                    if o!=me: others.append(o)
            if b.get('type')=='tool_result' and re.search(r'gold\\*"\s*:',json.dumps(b.get('content'))): key=True
    return p[:230],me,hit,key,sorted(set(others))
with ThreadPoolExecutor(8) as ex: R=list(ex.map(one,glob.glob(sys.argv[1]+'/*.jsonl')))
import collections
print(len(R),collections.Counter(re.sub(r'\b[erstq]\d{2,3}\b','X',r[0])[:110] for r in R).most_common(12))
print('KEY SEEN',[(r[1],r[0][:80]) for r in R if r[3]])
for r in R:
    if (r[2] or r[4]) and not (r[1] or '').startswith('s'): print(r[1],r[2][:2],r[4][:6])
