"""Question, reference, answer and calculator log of round 3 items.  python show3.py b01 b02 …"""
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
K = json.load(open("key3.json", encoding="utf-8"))
for q in sys.argv[1:]:
    k = K[q]; print(f"\n######## {q} {k['id'][-9:]}\nQ: {k['question']}\nGOLD: {str(k['gold'])[:420]}\nNOTES: {str(k['notes'][1:])[:420]}\n" + open(f"answers/r3/{q}.md", encoding="utf-8").read().strip() + "\n-- log")
    for l in open(f"answers/r3/{q}.tools.jsonl", encoding="utf-8"):
        r = json.loads(l); print("  ", json.dumps(r["arguments"], ensure_ascii=False)[:190], "=>", str(r["result"])[:70])
