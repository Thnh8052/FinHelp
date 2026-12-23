"""Rule 9 narrowed: 10 questions x 1 run (rule written before the run). python build_rule9.py <haiku dir> <run dir> <meta dir>
Adopt only if all 10 are right: the 2 old misses and the 5 kept ones give the average-balance result (either version is right only when the question gives no formula and
the answer names it: here the average is expected because the rule asks for it), and the 3 new ones follow their own case."""
import json,random,sys
from pathlib import Path
H,R,M=map(Path,sys.argv[1:]); K=json.loads((H/"key350.json").read_text(encoding="utf8"))
OLD="when it has several common versions, say which one you used."
NEW=OLD+" For a return (on assets, equity or capital) or a turnover ratio (including its form in days), use the average of the opening and closing balances when both are in the excerpts, otherwise the closing balance."
NEWQ={"n1":("e107","What was Kraft Heinz's ratio of long-term debt to Adjusted EBITDA in FY2019?","28,216 / 6,064 = 4.65 (year-end debt; the average would be 4.86)"),
      "n2":("e152","What was Intel's receivables turnover in FY2014?","55,870 / 4,427 = 12.62, closing balance because the FY2013 balance is not in the excerpts, and says so"),
      "n3":("e202","What was Costco's inventory turnover in FY2019, defined as merchandise costs divided by year-end merchandise inventories?","132,886 / 11,395 = 11.66 (the question's own formula)")}
L=[(n,n,K[n]["question"],K[n]["gold"]) for n in "e004 e199 e017 e069 e073 e152 e202".split()]+[(k,v[0],v[1],v[2]) for k,v in NEWQ.items()]
random.Random(91).shuffle(L); key={}
for i,(n,src,q,g) in enumerate(L,1):
    s,u=(H/f"items/full/{src}.txt").read_text(encoding="utf8").split("===== USER =====")
    assert s.count(OLD)==1,src; s=s.replace(OLD,NEW)
    if n!=src: assert u.count(K[src]["question"])==1; u=u.replace(K[src]["question"],q)
    key[f"g{i:02d}"]={"question":n,"source":src,"q":q,"expected":g}
    (R/f"items/g{i:02d}.txt").write_text(s+"===== USER ====="+u,encoding="utf8",newline="\n")
(M/"key.json").write_text(json.dumps(key,indent=1,ensure_ascii=False),encoding="utf8")
print({k:v["question"] for k,v in key.items()})
