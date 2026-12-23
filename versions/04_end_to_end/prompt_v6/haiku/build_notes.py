"""The same questions with the three notes of target_scope.from_names removed (../RULE_BO_GHI_CHU.md). 0 API calls.  python haiku/build_notes.py <main folder> <isolated folder>"""
import hashlib, json, random, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_v6 as v
g, H, O = v.generator, Path(__file__).resolve().parent, Path(sys.argv[2])
BAD = ("The question is about these sources:", "Shown to the user above your answer, so use it and do not repeat it:", "End the answer with one short sentence telling the user")
OFF = "e256 e260 e276 e278 e280 e301 e314 e339 e347".split()
order = sorted(v.load_items(), key=lambda i: i["id"]); random.Random(350).shuffle(order)
item = {f"e{n:03d}": i for n, i in enumerate(order, 1)}
A, B = ["e221", "e256"], "e035 e072 e076 e077 e177 e179 e211 e228 e252 e303 e322 e323 e333".split()
pool = [e for e in sorted(item) if e > "e250" and e not in A + B + OFF and any(n.startswith(BAD[0]) for n in item[e]["req"]["v6"].get("notes") or [])]
r = random.Random(20261224); fb = [e for e in pool if item[e]["id"].startswith("fin")]; md = [e for e in pool if e not in fb]
C = sorted(r.sample(md, 8) + r.sample(fb, 7))
runs = [e for e in A for _ in range(3)] + B + C; r.shuffle(runs)
key = {}
for n, e in enumerate(runs, 1):
    it = item[e]; msgs = g.tool_messages(it["req"]["v6"]["messages"]); full = msgs[0]["content"]
    lines = full.split("\n"); keep = [l for l in lines if not (l.startswith("- ") and l[2:].startswith(BAD))]
    gone = len(lines) - len(keep); s = "\n".join(keep)
    s = re.sub(r"\nNotes for this question \([^\n]*\):\n(?!- )", "\n", s)
    assert gone >= 1 and not any(b in s for b in BAD), e
    text = lambda x: "===== SYSTEM =====\n" + x + "\n\n===== USER =====\n" + "\n\n".join(m["content"] for m in msgs[1:])
    old = H / f"items/full/{e}.txt"
    if e > "e250": assert old.read_text(encoding="utf-8") == text(full), e   # only the notes differ from the stored run
    name = f"n{n:02d}"; key[name] = {"e": e, "group": "A" if e in A else "B" if e in B else "C", "id": it["id"], "question": it["question"], "gold": it["gold"].get("answer"),
                                     "removed": [l for l in lines if l not in keep], "left": [x for x in it["req"]["v6"].get("notes") or [] if not x.startswith(BAD)]}
    (O / "items").mkdir(parents=True, exist_ok=True); (O / "answers").mkdir(exist_ok=True)
    (O / "items" / f"{name}.txt").write_text(text(s), encoding="utf-8", newline="\n")
(H / "key_notes.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(key), "runs; C =", C); print(s[s.find("</metadata>"):][:500])
