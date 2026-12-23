"""The two answers of a question next to the gold, for reading by hand, and the machine counts. 0 API calls.
python show_c2.py                 counts    |  python show_c2.py hard|fb|gold <from> <to> [chars]"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
ARMS = {a: {r["id"]: r for r in map(json.loads, open(HERE / "results" / "c2" / f"{a}.jsonl", encoding="utf-8")) if r.get("answer_raw") is not None} for a in ("v6_now", "v6_form")}
GOLD = {x["id"]: x["gold"] for x in json.loads((HERE / "haiku" / "key_full2.json").read_text(encoding="utf-8")).values()}
HARD = {f"{n}:{x['id']}": x for n, x in json.loads((HERE / "haiku" / "key_c2base.json").read_text(encoding="utf-8")).items()}


def shown(r):
    return re.sub(r"<answer_meta>.*", "", r.get("answer_shown") or r["answer_raw"], flags=re.S).strip()


if len(sys.argv) == 1:
    for a, rows in ARMS.items():
        rs = list(rows.values())
        calls = [t for r in rs for t in r["tool_trace"]]
        calc = [t for t in calls if t["name"] == "calculate"]
        errors = [t["result"]["error"] for t in calc if "error" in t["result"]]
        secs = sorted(r["seconds"] for r in rs)
        print(a, len(rs), "| USD", round(sum(r["cost_usd"] for r in rs), 4), "| rounds", sum(r["calls"] for r in rs), "| seconds median", secs[len(secs) // 2], "p90", secs[int(.9 * len(secs))])
        print("  calculate", len(calc), "compare", len(calls) - len(calc), "| errors", Counter(e.split(":")[0] for e in errors), "| questions without a tool", sum(not r["tool_trace"] for r in rs))
        print("  empty", [i for i, r in rows.items() if not r["answer_raw"].strip()], "blocked", [i for i, r in rows.items() if r.get("outcome") == "blocked"],
              "no metadata", [i for i, r in rows.items() if "<answer_meta>" not in r["answer_raw"]], "markup", [i for i, r in rows.items() if "DSML" in r["answer_raw"] or "tool_calls" in r["answer_raw"]])
        print("  excerpt word", sum(bool(re.search(r"\bexcerpts?\b|đoạn trích", shown(r), re.I)) for r in rs), "| words median", sorted(len(shown(r).split()) for r in rs)[len(rs) // 2])
        print("  listed missing", [(i, [x["name"] for t in r["tool_trace"] if t["name"] == "calculate" for x in (json.loads(t["arguments"]).get("inputs") or []) if str(x.get("value")).lower() == "missing"])
                                   for i, r in rows.items() if '"missing"' in json.dumps([t["arguments"] for t in r["tool_trace"]]).replace("\\", "")])
else:
    name, a, b, size = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int((sys.argv + ["900"])[4])
    for n, i in list(enumerate(sorted(i for i, r in ARMS["v6_now"].items() if r["set"] == name), 1))[a - 1:b]:
        print(f"\n######## {n} {i}\nQ: {ARMS['v6_now'][i]['question'][:420]}\nGOLD: {str(HARD[i]['gold'] if i in HARD else GOLD[i])[:480]}" + (f"\nTAKEN OUT: {HARD[i]['gone']}" if i in HARD else ""))
        for arm, rows in ARMS.items():
            if r := rows.get(i):
                tools = "; ".join(re.sub(r'[{}"]', "", t["arguments"])[:230] + " => " + str(t["result"])[:110] for t in r["tool_trace"] if t["name"] == "calculate") if name == "hard" else f"{len(r['tool_trace'])} calls"
                print(f"--- {arm} [{tools}]\n{re.sub(chr(10) + '+', chr(10), shown(r))[:size]}")
