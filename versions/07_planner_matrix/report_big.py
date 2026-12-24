"""Tables of run_big.py, from the stored rows only: python report_big.py assign | 84 | 134"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
sys.stdout.reconfigure(encoding="utf-8")
from _shared.datasets import load_audit_chunks, load_fb150, load_gold_v2, nd  # noqa: E402
from _shared.stats import exact_sign_test, paired_bootstrap_ci  # noqa: E402

load = lambda t: {r["id"]: r for r in map(json.loads, (HERE / "results" / f"{t}.jsonl").read_text(encoding="utf-8").splitlines())}  # noqa: E731
pct = lambda k, n: f"{k}/{n} = {100 * k / n:.2f} %"  # noqa: E731


def compare(name, a, b, ids):
    va, vb = [bool(a[i]["comp"]) for i in ids], [bool(b[i]["comp"]) for i in ids]
    up, down, p = exact_sign_test(vb, va)
    print(f"  {name}: {100 * sum(va) / len(ids):.2f} -> {100 * sum(vb) / len(ids):.2f}  {'%+.2f [%.2f; %.2f]' % paired_bootstrap_ci(vb, va)}  +{up}/-{down}  p {p:.4g}")


def assign():
    for size, ref in (("13k", "plan_full_13k"), ("8192", "curve_plan_8192"), ("6", "plan_full_6")):
        a, s = load(ref), load(f"spread_{size}")
        assert set(a) == set(s) and len(a) == 187
        print(f"{size}: searches {sum(r['searches'] for r in a.values()) / 187 if 'searches' in next(iter(a.values())) else 0:.1f} assigned, {sum(r['searches'] for r in s.values()) / 187:.1f} spread;"
              f" pairs {sum(r['pairs'] for r in a.values()) / 187:.0f} / {sum(r['pairs'] for r in s.values()) / 187:.0f}; tokens {sum(r['tokens'] for r in a.values()) / 187:.0f} / {sum(r['tokens'] for r in s.values()) / 187:.0f}")
        differ = [i for i in a if s[i]["searches"] != a[i].get("searches")]
        compare("spread -> assigned, all 187", s, a, sorted(a))
        compare(f"  the {len(differ)} questions whose searches differ", s, a, sorted(differ))
        for sp in ("dev", "test"):
            compare("  " + sp, s, a, sorted(i for i in a if a[i]["split"] == sp))


def store(n):
    doc = {c["chunk_id"]: nd(c["doc_id"]) for s in ("eval_84", "heldout_50") for c in load_audit_chunks("st1024_chandra", s)}
    ch = json.loads((HERE / "results" / f"big{n}_choice.json").read_text(encoding="utf-8"))
    need, code = {i: set(v) for i, v in ch["need"].items()}, {i: set(v) for i, v in ch["code"].items()}
    arms = {t: load(f"{PRE}big{n}_{t}") for t in ("shared_Q", "shared_QS", "code", "gold")}
    text = {q["financebench_id"]: q for q in [*load_gold_v2(), *load_fb150()]}
    groups = {"MultiDoc": [i for i in need if not i.startswith("financebench")], "FinanceBench": [i for i in need if i.startswith("financebench")]}
    for g, ids in groups.items():
        if not ids:
            continue
        k = len(ids)
        print(f"== store of {n}, {g}, {k} questions, reports needed {sum(len(need[i]) for i in ids) / k:.2f}")
        for t, rows in arms.items():
            assert set(rows) == set(need)
            docs = {i: [doc[c] for c in rows[i]["chunks"]] for i in ids}
            chosen = {"code": code, "gold": need}.get(t)
            print(f"  {t:10}" + (f" chosen {sum(len(chosen[i]) for i in ids) / k:.2f} exact {pct(sum(chosen[i] == need[i] for i in ids), k)} missing {sum(not need[i] <= chosen[i] for i in ids)}" if chosen else "")
                  + f" | reports sent {sum(len(set(docs[i])) for i in ids) / k:.2f} | needed present {pct(sum(need[i] <= set(docs[i]) for i in ids), k)} | complete {pct(sum(bool(rows[i]['comp']) for i in ids), k)}"
                  f" | excerpts {sum(map(len, docs.values())) / k:.1f} tokens {sum(rows[i]['tokens'] for i in ids) / k:.0f} pairs {sum(rows[i]['pairs'] for i in ids) / k:.0f}")
        for x, y in (("shared_QS", "shared_Q"), ("shared_Q", "code"), ("shared_QS", "code"), ("code", "gold")):
            compare(f"{x} -> {y}", arms[x], arms[y], ids)
        inexact = [i for i in ids if code[i] != need[i]]
        if inexact:
            compare(f"code -> gold on the {len(inexact)} questions code does not choose exactly", arms["code"], arms["gold"], inexact)
        for i in ids:
            if arms["gold"][i]["comp"] and not arms["code"][i]["comp"]:
                print("    lost by code:", i, sorted(need[i]), f"{len(code[i])} chosen", sorted(code[i])[:5], "|", text[i]["question"][:120])


PRE = "v6_" if "v6" in sys.argv[2:] else ""  # v6: rows of run_v6_whole.py
assign() if sys.argv[1] == "assign" else store(sys.argv[1])
