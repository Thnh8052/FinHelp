"""Every Haiku run: which other files it opened before writing its answer, and whether a reference answer appeared in any tool result."""
import sys,glob,json,re,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H=Path(sys.argv[2]); K=json.loads((H/"key350.json").read_text(encoding="utf8"))
FILE=re.compile(r'key\w*\.json|HAIKU_THU|RULE_\w+|TRACE\d*\.md|check\w*\.py|show\w*\.py|(?:answers|logs|items|trace)/[\w/]*?\w+\.(?:md|txt|json\w*)')
def one(f):
    first=None; opened=[]; res=[]; wrote=None; n=0
    for l in open(f,encoding='utf8'):
        try: r=json.loads(l)
        except Exception: continue
        c=(r.get('message') or {}).get('content')
        if first is None and r.get('type')=='user': first=c if isinstance(c,str) else json.dumps(c,ensure_ascii=False)
        for b in c if isinstance(c,list) else []:
            if b.get('type')=='tool_use':
                n+=1; x=json.dumps(b['input'],ensure_ascii=False).replace('\\\\','/')
                if wrote is None and re.search(r'answers/',x) and (b['name']=='Write' or '<<' in x or '> answers' in x): wrote=n
                if b['name'] in('Bash','Read','Grep','PowerShell'): opened+=[(n,o) for o in FILE.findall(x.split('<<')[0])]
            if b.get('type')=='tool_result': res.append((n,json.dumps(b.get('content'),ensure_ascii=False)))
    m=re.search(r'\b([a-es]\d{2,3}|r\d\d)\b',(first or '').replace('answer-behavior','')); me=m.group(1) if m else '?'
    g=(K.get(me) or {}).get('gold') if isinstance(K,dict) else None
    keyseen=[i for i,t in res if re.search(r'\\*"gold\\*"\s*:',t)]
    goldseen=[i for i,t in res if g and len(g)>40 and json.dumps(g,ensure_ascii=False)[1:-1][:60] in t.replace('\\\\','\\')]
    other=[(i,o) for i,o in opened if me not in o]
    return me,wrote,keyseen,goldseen,other,(first or '')[:90]
with ThreadPoolExecutor(8) as ex: R=list(ex.map(one,glob.glob(sys.argv[1]+'/*.jsonl')))
print(len(R),collections.Counter(r[0][0] for r in R)); E=[r for r in R if re.fullmatch(r'e\d{3}',r[0])]
print('e runs',len(E),'distinct',len({r[0] for r in E}),'| key/gold text seen:',[(r[0],r[1],r[2],r[3]) for r in E if r[2] or r[3]])
print('e runs that opened another file:'); 
for r in E:
    if r[4]: print(' ',r[0],'wrote at',r[1],r[4][:6])
print('OTHERS key seen',[(r[0],r[1],r[2],r[5][:60]) for r in R if r not in E and (r[2] or r[3]) and r[0][0]!='s'])
print('OTHERS key file opened',[(r[0],r[1],r[4][:4]) for r in R if r not in E and r[0][0]!='s' and any('key' in o or 'HAIKU' in o or 'RULE' in o for _,o in r[4])])
