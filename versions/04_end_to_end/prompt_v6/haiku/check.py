"""Answers and trace reports of the Haiku trial checked by code. 0 calls."""
import json, os, re, secrets, sys
from pathlib import Path
H = Path(__file__).resolve().parent; os.environ.setdefault("SECRET_KEY", secrets.token_hex(32)); sys.path.insert(0, str(H.parents[3] / "backend")); sys.stdout.reconfigure(encoding="utf-8")
from app.modules.generation import generator as g
from app.modules.generation.answer_check import policy
key = json.loads((H / "key.json").read_text(encoding="utf-8")); norm = lambda s: re.sub(r"[\s`*]+", " ", s).strip(" .").lower()
quoted = found = 0
for n, k in sorted(key.items(), key=lambda x: (x[1]["id"], x[1]["arm"], x[0])):
    text, meta = g.split_answer((H / "answers" / f"{n}.md").read_text(encoding="utf-8")); item = (H / "items" / f"{n}.txt").read_text(encoding="utf-8")
    system = norm(item.split("===== USER =====")[0]); lines = [l for l in text.splitlines() if l.strip()]
    calls = [json.loads(l) for l in (H / "answers" / f"{n}.tools.jsonl").read_text(encoding="utf-8").splitlines()]
    ex = sum("1,185 + 454" in json.dumps(c) or "label one" in json.dumps(c) for c in calls)
    print(n, k["id"][-9:], k["arm"], "| words", len(text.split()), "| table" if any(l.startswith("|") for l in lines) else "| -", "| meta", bool(meta and meta.get("valid")), meta and meta.get("status"), "| leak", bool(policy.leaked(text)), "| calls", len(calls) - ex)
    f = H / "trace" / f"{n}.json"
    if not f.exists(): print("   no trace yet"); continue
    t = json.loads(f.read_text(encoding="utf-8")); miss = []
    for q in [x[s] for x in t["conflicts"] for s in "ab"] + [x["words"] for x in t["unclear"]]:
        quoted += 1; ok = all(norm(p) in system for p in re.split(r"\.\.\.|…", q) if p.strip()); found += ok; miss += [] if ok else [q[:90]]
    top = 18 if k["arm"] == "draft" else 21
    bad = [r for p in t["parts"] for r in map(str, p["rules"]) if r.isdigit() and int(r) > top]
    print("   not in the prompt:", miss, "| rule numbers that do not exist:", bad, "| broken by its own account:", [x["rule"] for x in t["not_followed"]])
print("quotes", quoted, "really in the prompt", found)
