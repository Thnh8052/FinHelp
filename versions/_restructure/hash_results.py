"""sha256 of every file under versions/**/results/** except wall-clock logs (run.log, *.log); usage: hash_results.py <out.json>"""
import hashlib, json, os, sys
from pathlib import Path
V = Path(__file__).resolve().parents[1]
out = {}
for root, dirs, files in os.walk(V):
    dirs[:] = [d for d in dirs if d not in ("_data", "_restructure", "__pycache__")]
    for f in files:
        p = Path(root) / f
        rel = p.relative_to(V).as_posix()
        if "/results/" in "/" + rel and not f.endswith(".log"):
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
json.dump(out, open(sys.argv[1], "w"), indent=0, sort_keys=True)
print(len(out), "files hashed ->", sys.argv[1])
