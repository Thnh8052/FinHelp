"""Eight wrong answers again: current prompt x2 and one-rule variants x3 (RULE_RERUN.md). 0 API calls.  python build_rerun.py"""
import json, random
from pathlib import Path
H = Path(__file__).resolve().parent
V = {
 "R9": ("If it gives none, use the standard formula, state it, and calculate with exactly the items it names;",
        "If it gives none, use the standard formula, state it, and calculate with exactly the items it names; a ratio that sets a full-year amount against a balance-sheet amount uses the average of the opening and closing balances when both are in the excerpts, otherwise the closing balance;"),
 "R10": ("If you cannot, say in the conclusion that the sides are not fully comparable.",
         "If you cannot, still give the result from the closest figures there are, and say in the conclusion what differs; leave a result out only when the difference would make it misleading."),
 "R6": ("take the closest name and say briefly what it includes.",
        "take the one the report describes in the question's own words, otherwise the closest name, and say briefly what it includes."),
 "R18": ("A list gives every item the excerpts name.",
         "A list gives every item the excerpts name. If the excerpts divide the same total in more than one way (by segment, product, region) and the question does not say which, answer for each division."),
 "R11a": ("The same item under another name, or printed rounded, is not missing.",
          "The same item under another name, printed rounded, or described only in words is not missing: a sentence that says how it moved answers a question about its direction."),
 "R11b": ("The same item under another name, or printed rounded, is not missing.",
          "The same item under another name, or printed rounded, is not missing. A named measure that is not printed, but follows from printed lines by its usual meaning, is calculated, with the steps shown."),
 "R21": ("If the question sets its own fallback, apply it.",
         "If the question says what to do when something is missing or does not fit, do exactly that, with the reason it asks for."),
}
TRY = {"R9": ["e004","e199"], "R10": ["e008","e205"], "R6": ["e205"], "R18": ["e106"], "R11a": ["e128"], "R11b": ["e234"], "R21": ["e151"]}
base = [(e, "v6", n) for e in "e004 e008 e106 e128 e151 e199 e205 e234".split() for n in (1, 2)]
var = [(e, r, n) for r, es in TRY.items() for e in es for n in (1, 2, 3)]
random.Random(23).shuffle(base); random.Random(24).shuffle(var)
for d in ("items/rerun", "answers/rerun", "logs/rerun"): (H / d).mkdir(parents=True, exist_ok=True)
key = {}
for i, (e, arm, n) in enumerate(base + var, 1):
    t = (H / f"items/full/{e}.txt").read_text(encoding="utf-8")
    if arm != "v6":
        old, new = V[arm]; s, u = t.split("===== USER =====")
        assert s.count(old) == 1, arm
        t = s.replace(old, new) + "===== USER =====" + u
    key[f"s{i:02d}"] = {"question": e, "arm": arm, "run": n}
    (H / f"items/rerun/s{i:02d}.txt").write_text(t, encoding="utf-8", newline="\n")
(H / "key_rerun.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
print(len(base), len(var))
