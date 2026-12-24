"""Open the blind key and set the hand grades beside the machine labels: python hand_table.py"""
import json, re
from collections import Counter, defaultdict
from pathlib import Path

RUN = Path(__file__).parent / "results" / "run2"


def load(path):
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def table():
    key = json.loads((RUN / "read_key.json").read_text(encoding="utf-8"))
    grade = {}
    for line in (RUN / "hand_grades.txt").read_text(encoding="utf-8").splitlines():
        if found := re.match(r"(A\d{3}) ([RDWN])\b\s*(.*)", line):
            grade[found[1]] = (found[2], found[3])
    judge = {arm: {r["id"]: r["grade"] for r in load(RUN / arm / "judge.jsonl")} for arm in ("v5", "v6")}
    rows = defaultdict(dict)
    for label, (qid, arm) in key.items():
        rows[qid][arm] = (label, *grade.get(label, ("R", "")), judge[arm].get(qid))
    return rows


if __name__ == "__main__":
    rows = table()
    for name, part in (("fb", lambda q: q.startswith("finance")), ("several", lambda q: not q.startswith("finance"))):
        for arm in ("v5", "v6"):
            picked = [r[arm] for q, r in rows.items() if part(q)]
            print(name, arm, len(picked), "hand", dict(Counter(p[1] for p in picked)), "judge", dict(Counter(p[3] for p in picked)))
    print("hand pairs v5/v6", Counter((r["v5"][1], r["v6"][1]) for r in rows.values()))
    for q, r in sorted(rows.items()):
        if any(r[a][1] != "R" or r[a][3] != "correct" for a in r):
            print(q.replace("financebench_id_", "FB"), "|", *[f"{a}:{r[a][0]} {r[a][1]}/{r[a][3]} {r[a][2][:70]} |" for a in ("v5", "v6")])
