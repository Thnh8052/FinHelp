"""Which runs opened a file they should not have: tool inputs AND results of each agent transcript.  python leak.py <subagents dir> <tasks.txt or -> """
import sys,glob,json,re,os,time
P=sys.argv[1]; R={}
BAD=re.compile(r'RULE_RERUN|key_rerun|build_rerun|show_rerun|key350|key_recheck|HAIKU_THU|answers/full|answers/recheck|sweep|GRADING|rule_',re.I)
for f in glob.glob(P+'/*.jsonl'):
    if time.time()-os.path.getmtime(f)>7200: continue
    t=open(f,encoding='utf8').read(); m=re.search(r'ITEM = (s\d\d)',t)
    if not m: continue
    s=m.group(1); think=0; used=[]; seen=False
    for l in t.splitlines():
        r=json.loads(l); c=(r.get('message') or {}).get('content')
        for b in c if isinstance(c,list) else []:
            if b.get('type')=='thinking': think+=len(b.get('thinking') or '')
            if b.get('type')=='tool_use':
                x=json.dumps(b['input'])
                if b['name']!='Write' and BAD.search(x): used.append(x[:170])
            if b.get('type')=='tool_result' and ('Lượt đúng khi' in json.dumps(b,ensure_ascii=False) or '"arm": ' in str(b.get('content')) or '"arm\\": ' in json.dumps(b)): seen=True
    R[s]=(seen,think,used)
print('agents seen',len(R))
for s in sorted(R): 
    if R[s][0] or R[s][2]: print(s,'SAW ANSWERS/KEY' if R[s][0] else 'named only',R[s][1:])
print('thinking stored in',[s for s in R if R[s][1]])
