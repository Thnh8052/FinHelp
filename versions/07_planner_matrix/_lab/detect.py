"""Can code tell that a plan chose the wrong documents? Signal: the documents the question names (company + year, rule R5) against the plan's."""
import lab, parts
from plans import searched
for name, src in parts.SETS.items():
    n = err = caught = false = extra_err = extra_caught = extra_false = silent = 0
    miss_ids = []
    for i, p in src.items():
        q = parts.GOLD[i]; need = {lab.nd(d) for d in q.get("required_docs") or []}
        if not need or not p: continue
        n += 1
        got, named = searched(parts.low(p), parts.WS[i]), set(parts.NAMED[i])
        wrong, flag = bool(need - got), bool(named - got)
        err += wrong; caught += wrong and flag; false += flag and not wrong
        surplus, sflag = bool(got - need), bool(named) and bool(got - named)
        extra_err += surplus; extra_caught += surplus and sflag; extra_false += sflag and not surplus
        if wrong and not flag: miss_ids.append((i, "names nobody" if not named else "named set lacks it"))
    print(f"{name:6} plans {n} | missing a needed doc {err}: flagged {caught} | false flags {false} of {n-err} | surplus doc {extra_err}: flagged {extra_caught}, false {extra_false} of {n-extra_err} | unflagged {len(miss_ids)} {[r for _, r in miss_ids].count('names nobody')} name nobody", miss_ids[:3] if name=='real' else "")
named = [i for i in parts.GOLD if parts.GOLD[i].get("required_docs")]
print("questions naming a company", sum(bool(parts.NAMED[i]) for i in named), "of", len(named))
