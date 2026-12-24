"""The 20 answers of ../RULE_CACH_TINH.md with the calculation written by code. python haiku/show_calc.py <isolated folder> <from> <to>"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.stdout.reconfigure(encoding="utf-8")
from proto_cach_tinh import block, reps
H, O = Path(__file__).resolve().parent, Path(sys.argv[1]); key = json.loads((H / "key_calc.json").read_text(encoding="utf-8"))
for n, x in list(key.items())[int(sys.argv[2]) - 1:int(sys.argv[3])]:
    f, g = O / "answers" / f"{n}.md", O / "answers" / f"{n}.tools.jsonl"
    if not f.exists(): print("\n########", n, "NOT DONE"); continue
    text = re.sub(r'(<answer_meta>|\n\{"status").*', "", f.read_text(encoding="utf-8"), flags=re.S).strip()
    trace = [{"name": t["name"], "arguments": json.dumps(t["arguments"]), "result": t["result"]} for t in map(json.loads, g.read_text(encoding="utf-8").splitlines())] if g.exists() else []
    print(f"\n######## {n} {x['id'][-9:]} | {x['question'][:230]}\nGOLD: {str(x['gold'])[:260]}\n---\n{re.sub(chr(10) + '+', chr(10), text)}\n--- code: {'| errors ' + str(sum('error' in t['result'] for t in trace)) if trace else 'no tool'}\n" + "\n".join(block({"tool_trace": trace}, x["vi"])) + f"\n--- 3+ times: {reps(text)}")
