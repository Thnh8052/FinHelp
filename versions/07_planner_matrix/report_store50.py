"""Tables of run_store50.py, from the stored rows only: python report_store50.py"""
import collections
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
sys.stdout.reconfigure(encoding="utf-8")
from _shared.datasets import load_audit_chunks, load_gold_v2, nd  # noqa: E402
from _shared.stats import exact_sign_test, paired_bootstrap_ci  # noqa: E402

DOC = {c["chunk_id"]: nd(c["doc_id"]) for c in load_audit_chunks("st1024_chandra", "heldout_50")}
CH = json.loads((HERE / "results" / "big50_choice.json").read_text(encoding="utf-8"))
NEED = {i: set(v) for i, v in CH["need"].items()}
Q = {q["financebench_id"]: q for q in load_gold_v2()}
load = lambda t: {r["id"]: r for r in map(json.loads, (HERE / "results" / f"{t}.jsonl").read_text(encoding="utf-8").splitlines()) if r["id"] in NEED}  # noqa: E731
ARMS = {t: load(t) for t in ("big50_shared_Q", "big50_shared_QS", "big50_code", "big50_gold")}
SMALL = {t: load(t) for t in ("pool_full_13k", "code_full_13k", "plan_full_13k")}
CHOSEN = {"big50_code": {i: set(v) for i, v in CH["code"].items()}, "big50_gold": NEED}


def row(name, rows):
    assert set(rows) == set(NEED), (name, len(rows))
    n, docs = len(rows), {i: [DOC[c] for c in r["chunks"]] for i, r in rows.items()}
    p = lambda k: f"{k}/{n} = {100 * k / n:.2f} %"  # noqa: E731
    ch = CHOSEN.get(name)
    split = lambda s: f"{sum(r['comp'] for r in rows.values() if r['split'] == s)}/{sum(r['split'] == s for r in rows.values())}"  # noqa: E731
    print(f"{name:18} needed {sum(map(len, NEED.values())) / n:.2f} | chosen {sum(len(ch[i]) for i in ch) / n if ch else float('nan'):.2f} exact {p(sum(ch[i] == NEED[i] for i in ch)) if ch else '-'}"
          f" | reports sent {sum(len(set(d)) for d in docs.values()) / n:.2f} all needed present {p(sum(NEED[i] <= set(docs[i]) for i in rows))}"
          f" excerpts from needed {100 * sum(d in NEED[i] for i in rows for d in docs[i]) / sum(map(len, docs.values())):.1f} % | complete {p(sum(r['comp'] for r in rows.values()))} dev {split('dev')} test {split('test')}"
          f" | excerpts {sum(map(len, docs.values())) / n:.1f} tokens {sum(r['tokens'] for r in rows.values()) / n:.0f} pairs {sum(r['pairs'] for r in rows.values()) / n:.0f}")


def compare(x, y, a, b):
    ids = sorted(NEED)
    va, vb = [bool(a[i]["comp"]) for i in ids], [bool(b[i]["comp"]) for i in ids]
    up, down, p = exact_sign_test(vb, va)
    print(f"{x} -> {y}: {'%+.2f [%.2f; %.2f]' % paired_bootstrap_ci(vb, va)}  +{up}/-{down}  p {p:.4g}")


if __name__ == "__main__":
    print("== whole store of 50 reports")
    for t, r in ARMS.items():
        row(t, r)
    print("== the same questions in their notebook (stored results)")
    for t, r in SMALL.items():
        row(t, r)
    print("== paired differences")
    for x, y in (("big50_shared_QS", "big50_shared_Q"), ("big50_shared_Q", "big50_code"), ("big50_shared_QS", "big50_code"), ("big50_code", "big50_gold")):
        compare(x, y, ARMS[x], ARMS[y])
    compare("notebook code", "store code", SMALL["code_full_13k"], ARMS["big50_code"])
    compare("notebook shared QS", "store shared QS", SMALL["pool_full_13k"], ARMS["big50_shared_QS"])
    print("== by question shape (complete)")
    for s, n in collections.Counter(Q[i]["structure"] for i in NEED).most_common():
        print(f"  {s:26} n={n:3}", {t[6:]: sum(r[i]["comp"] for i in NEED if Q[i]["structure"] == s) for t, r in ARMS.items()})
    print("== questions where code chose something else than the needed reports")
    for i, v in CH["code"].items():
        if set(v) != NEED[i]:
            print(" ", i, "needed", sorted(NEED[i]), "chosen", v, "| complete: code", ARMS["big50_code"][i]["comp"], "gold", ARMS["big50_gold"][i]["comp"], "|", Q[i]["question"][:140])
