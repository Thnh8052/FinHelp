"""Paired comparisons of run_v6.py, from the stored rows only: python report_v6.py"""
import json, pathlib, sys
from collections import Counter
HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
sys.stdout.reconfigure(encoding="utf-8")
from _shared.stats import exact_sign_test, paired_bootstrap_ci  # noqa: E402
load = lambda t: {r["id"]: r for r in map(json.loads, (HERE / "results" / f"{t}.jsonl").read_text(encoding="utf-8").splitlines())}  # noqa: E731


def cmp(name, a, b, split=None):
    a, b = load(a), load(b)
    ids = [i for i in a if split is None or a[i]["split"] == split]
    assert set(a) == set(b)
    va, vb = [bool(a[i]["comp"]) for i in ids], [bool(b[i]["comp"]) for i in ids]
    up, down, p = exact_sign_test(vb, va)
    print(f"{name:44} {100*sum(va)/len(ids):6.2f} -> {100*sum(vb)/len(ids):6.2f}  {'%+.2f [%.2f; %.2f]' % paired_bootstrap_ci(vb, va):26} +{up}/-{down}  p {p:.4g}")


FIN = "v6_plan_full_13k"
for s in (None, "dev", "test"):
    cmp(f"MAIN shared, same techniques -> final ({s or 'all'})", "v6_pool_full_13k", FIN, s)
for n, t in (("shared vector 6 -> final", "pool_Q_vec_6"), ("shared vector 13k -> final", "pool_Q_vec_13k"), ("every report searched alone -> final", "v6_each_full_13k"), ("code chooses -> planner chooses", "v6_code_full_13k"),
             ("step 4 (+ rerank) -> final", "plan_QS_hyb_rr_13k"), ("old final -> new final", "plan_full_13k"), ("by score -> round robin, 13k", "v6_by_score_13k"), ("sub-queries to all chosen reports -> final", "v6_spread_13k")):
    cmp(n, t, FIN)
cmp("shared, 6 excerpts -> planner, 6 excerpts", "v6_pool_full_6", "v6_plan_full_6")
cmp("by score -> round robin, 6", "v6_by_score_6", "v6_plan_full_6")
cmp("by score -> round robin, 8192", "v6_by_score_8192", "v6_abl_budget")
cmp("spread -> assigned, 6", "v6_spread_6", "v6_plan_full_6")
cmp("spread -> assigned, 8192", "v6_spread_8192", "v6_abl_budget")
print("-- one part removed")
for t in ("plan_Qfull_13k", "abl_subq_same_tokens", "abl_rerank", "abl_budget", "abl_bm25", "abl_doclane", "abl_windows", "abl_rel", "abl_r5"):
    cmp("final -> " + t, FIN, "v6_" + t)
print("-- where the evidence items are lost")
for t in ("stage_pool_Q_vec_6", "v6_pool_full_6", "v6_pool_full_13k", "v6_plan_full_6", FIN):
    print(f"{t:22}", dict(Counter(str(s) for r in load(t).values() for s in r["stages"])))
print("-- whole store of 50 (161 questions)")
for x, y in (("shared_QS", "shared_Q"), ("shared_Q", "code"), ("shared_QS", "code"), ("code", "gold")):
    cmp(f"{x} -> {y}", f"v6_big50_{x}", f"v6_big50_{y}")
for n, t in (("notebook shared", "v6_pool_full_13k"), ("notebook code", "v6_code_full_13k"), ("notebook planner", FIN)):
    ids = load("v6_big50_code")
    r = load(t)
    print(f"{n}: {sum(r[i]['comp'] for i in ids)}/{len(ids)}")
