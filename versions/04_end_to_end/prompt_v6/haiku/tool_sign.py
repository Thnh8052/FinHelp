"""tool_form.py with the sign note of the trial (sign_note.py) for the items listed in TRIAL_FOLDER/tool_items.txt."""
import json, os, secrets, sys
from pathlib import Path
H = Path(__file__).resolve().parent; O = Path(os.environ["TRIAL_FOLDER"])
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path[:0] = [str(H.parents[3] / "backend"), str(H.parent)]; sys.stdout.reconfigure(encoding="utf-8")
from app.modules.generation.calc_form import run_form
from sign_note import with_note
item, expression, *rest = sys.argv[1:]
args = json.dumps({"inputs": [dict(zip(("name", "value"), x.rsplit("=", 1))) for x in rest], "expression": expression})
out = run_form(args, (O / "items" / f"{item}.txt").read_text(encoding="utf-8").split("===== USER =====")[1])[0]
out = with_note(args, out) if item in (O / "tool_items.txt").read_text().split() else out
with open(O / "answers" / f"{item}.tools.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"arguments": args, "result": out}, ensure_ascii=False) + "\n")
print(json.dumps(out, ensure_ascii=False))
