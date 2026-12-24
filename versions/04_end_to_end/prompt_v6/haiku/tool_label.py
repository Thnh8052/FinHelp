"""The calculator for round 2 of ../RULE_CACH_TINH.md: the call's arguments come as JSON on standard input, so Vietnamese letters survive. TRIAL_FOLDER=... python haiku/tool_label.py ITEM calculate|compare"""
import json, os, secrets, sys
from pathlib import Path
H = Path(__file__).resolve().parent; O = Path(os.environ["TRIAL_FOLDER"])
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path.insert(0, str(H.parents[3] / "backend")); sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
from app.modules.generation.tool_func import run_compare
from app.modules.generation.calc_form import run_form
item, tool = sys.argv[1:]; args = sys.stdin.read()
source = (O / "items" / f"{item}.txt").read_text(encoding="utf-8").split("===== USER =====")[1]
out = run_form(args, source)[0] if tool == "calculate" else run_compare(args, source)
with open(O / "answers" / f"{item}.tools.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"name": tool, "arguments": json.loads(args), "result": out}, ensure_ascii=False) + "\n")
print(json.dumps(out, ensure_ascii=False))
