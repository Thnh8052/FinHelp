"""The production calculator from the command line: python tool.py <item> calculate "<expression>"  |  python tool.py <item> compare "label=value" "label=value" ..."""
import json, os, secrets, sys
from pathlib import Path
H = Path(__file__).resolve().parent
os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path.insert(0, str(H.parents[3] / "backend")); sys.stdout.reconfigure(encoding="utf-8")
from app.modules.generation.tool_func import dispatch_tool
item, name, *rest = sys.argv[1:]
args = {"expression": rest[0]} if name == "calculate" else {"items": [dict(zip(("label", "value"), x.rsplit("=", 1))) for x in rest]}
out = dispatch_tool(name, json.dumps(args), (H / "items" / f"{item}.txt").read_text(encoding="utf-8").split("===== USER =====")[1])
out = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
with open(H / "answers" / f"{item}.tools.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"name": name, "arguments": args, "result": out}, ensure_ascii=False) + "\n")
print(out)
