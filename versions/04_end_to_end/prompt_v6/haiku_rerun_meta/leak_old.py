import sys,glob,json,re,collections
from concurrent.futures import ThreadPoolExecutor
P=sys.argv[1]
BAD=re.compile(r'key350|key_recheck|key\.json|HAIKU_THU|RULE|GRAD|\bgold|answers/full/e(?!ITEM)|answers/recheck',re.I)
def one(f):
    t=open(f,encoding='utf8').read(); first=t.split('\n',1)[0]
    m=re.search(r'\b(e\d{3}|r\d\d)\b',first)
    if not m or 's0' in first and 'ITEM = s' in first: return None
    me=m.group(1); order=[]; res=[]
    for l in t.splitlines():
        r=json.loads(l); c=(r.get('message') or {}).get('content')
        for b in c if isinstance(c,list) else []:
            if b.get('type')=='tool_use':
                x=json.dumps(b['input'],ensure_ascii=False); order.append((b['name'],x))
            if b.get('type')=='tool_result':
                y=json.dumps(b.get('content'),ensure_ascii=False)
                if '\\"gold\\"' in y or 'gold' in y and 'financebench' in y.lower(): res.append(len(order))
    w=next((i for i,(n,x) in enumerate(order) if f'answers/full/{me}.md' in x.replace('\\\\','/') and (n=='Write' or '>' in x)),None)
    bad=[(i,x[-230:]) for i,(n,x) in enumerate(order) if BAD.search(x.replace(f'answers/full/{me}','')) and n not in('SubagentHandback',)]
    return me,w,bad,res
with ThreadPoolExecutor(8) as ex: R=[r for r in ex.map(one,glob.glob(P+'/*.jsonl')) if r]
print('runs',len(R),collections.Counter(r[0][0] for r in R))
g=[r for r in R if r[3]]; print('GOLD TEXT IN A RESULT:',[(r[0],r[3],r[1]) for r in g])
for r in R:
    if r[2]: print(r[0],'answer step',r[1],r[2][:2])
