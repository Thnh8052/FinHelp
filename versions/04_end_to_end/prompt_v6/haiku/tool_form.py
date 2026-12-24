"""The calculator form (C2) from the command line: python tool_form.py <item> calculate "<expression>" "name=value" ... | <item> compare "label=value" ..."""
import json, os, secrets, sys
from pathlib import Path
H = Path(__file__).resolve().parent; O = Path(os.environ.get("TRIAL_FOLDER", H))
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path.insert(0, str(H.parents[3] / "backend")); sys.stdout.reconfigure(encoding="utf-8")
from app.modules.generation.calc_form import run_form
from app.modules.generation.tool_func import run_compare
item, name, *rest = sys.argv[1:]
source = (O / "items" / f"{item}.txt").read_text(encoding="utf-8").split("===== USER =====")[1]
if name == "calculate":
    args = {"inputs": [dict(zip(("name", "value"), x.rsplit("=", 1))) for x in rest[1:]], "expression": rest[0]}
    out = run_form(json.dumps(args), source)[0]
else:
    args = {"items": [dict(zip(("label", "value"), x.rsplit("=", 1))) for x in rest]}
    out = run_compare(json.dumps(args), source)
with open(O / "answers" / f"{item}.tools.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"name": name, "arguments": args, "result": out}, ensure_ascii=False) + "\n")
print(json.dumps(out, ensure_ascii=False))
