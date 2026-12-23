"""Sonnet's grades against mine, item by item, with the prompt that wrote each answer. 0 calls.  python compare_judges.py"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).resolve().parent
lines = lambda p: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]  # noqa: E731
key = json.loads((D / "key_15.json").read_text())
sonnet = {int(r["item"]): r for p in sorted((D / "judge_sonnet").glob("set*.jsonl")) for r in lines(p)}
mine = {r["item"]: r for r in lines(D / "judge_mine.jsonl")}
print("graded by Sonnet:", len(sonnet), "missing:", [n for n in mine if n not in sonnet])
for arm in ("v5", "v6"):
    ns = [int(n) for n, (_, a) in key.items() if a == arm and int(n) in sonnet]
    for who, g in (("sonnet", sonnet), ("me", mine)):
        print(arm, who, "correct", sum(g[n]["grade"] == "correct" for n in ns), "of", len(ns), {r: sum(g[n]["reader"] == r for n in ns) for r in ("good", "acceptable", "poor")})
print("same grade", sum(sonnet[n]["grade"] == mine[n]["grade"] for n in sonnet), "same reader mark", sum(sonnet[n]["reader"] == mine[n]["reader"] for n in sonnet))
for n in sorted(sonnet, key=lambda n: (key[str(n)][0], key[str(n)][1])):
    s, m = sonnet[n], mine[n]
    print(f"\n[{n}] {key[str(n)][0][-9:]} {key[str(n)][1]} | sonnet {s['grade']}/{s['cause']}/{s['reader']} | me {m['grade']}/{m['cause']}/{m['reader']} ({m['fault']}){'   <<<' if s['grade'] != m['grade'] else ''}")
    print("   why:", s["why"][:260])
    for k in ("unsupported", "contradicts", "superfluous", "hard_to_read", "mixed_basis"):
        if s.get(k):
            print(f"   {k}:", (" || ".join(map(str, s[k])) if isinstance(s[k], list) else s[k])[:420])
