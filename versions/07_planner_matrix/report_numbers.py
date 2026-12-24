"""Every number the thesis takes from this folder: python report_numbers.py > NUMBERS.md (no GPU, no API; reads results/)"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V = Path(r"C:\Users\ThanhDz\Downloads\DATN_Finance\FinAnalyst-AI_production\versions")
sys.path.insert(0, str(V))
from _shared.stats import exact_sign_test  # noqa: E402

R = {}


def load(t):
    if t not in R:
        p = HERE / "results" / f"{t}.jsonl"
        R[t] = {r["id"]: r for r in map(json.loads, p.read_text(encoding="utf-8").splitlines())} if p.exists() else None
    return R[t]


vn = lambda x, d=2: f"{x:.{d}f}".replace(".", ",")  # noqa: E731
pc = lambda k, n: f"{vn(100 * k / n)} % ({k}/{n})"  # noqa: E731


def boot(d, n=10000, seed=20261218):
    d = np.asarray(d, dtype=float)
    x = np.random.default_rng(seed).integers(0, len(d), (n, len(d)))
    return np.percentile(100 * d[x].mean(1), [2.5, 97.5])


def cmp(name, a, b, f="comp", split=None):
    a, b = load(a) if isinstance(a, str) else a, load(b) if isinstance(b, str) else b
    if not a or not b:
        return
    ids = [i for i in b if split is None or b[i].get("split") == split]
    x, y = [bool(a[i][f]) for i in ids], [bool(b[i][f]) for i in ids]
    d = np.array(x, float) - np.array(y, float)
    lo, hi = boot(d)
    up, down, p = exact_sign_test(x, y)
    print(f"| {name} | {vn(100 * sum(y) / len(ids))} -> {vn(100 * sum(x) / len(ids))} | {'+' if d.mean() >= 0 else ''}{vn(100 * d.mean())} | [{vn(lo)}; {vn(hi)}] | +{up} / -{down} | {'< 0,001' if p < 0.001 else vn(p, 3)} |")


def row(t):
    r = load(t)
    if not r:
        return print(f"| {t} | (not run) |")
    v = list(r.values())
    s = lambda k: (sum(x["comp"] for x in v if x["split"] == k), sum(x["split"] == k for x in v))  # noqa: E731
    m = lambda f: sum(x[f] for x in v) / len(v)  # noqa: E731
    print(f"| {t} | {pc(sum(x['comp'] for x in v), len(v))} | {pc(*s('dev'))} | {pc(*s('test'))} | {vn(sum(len(x['chunks']) for x in v) / len(v))} | {m('tokens'):.0f} | {vn(100 * m('evidence_share'))} % | {vn(m('pairs'), 1)} |")


H = "|---|---|---|---|---|---|"
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("# MultiDoc-200, 187 questions, final chunk store\n\n| cell | all | dev | test | chunks | tokens | evidence share | rerank pairs |\n|---|---|---|---|---|---|---|---|")
    names = sorted(p.stem for p in (HERE / "results").glob("*.jsonl") if not p.stem.startswith(("fb_", "chk_")))
    for t in names:
        row(t)
    print(f"\n## Paired comparisons\n| | % | diff | 95 % CI | fixed / broken | p |\n{H}")
    cmp("PRIMARY: strongest shared search -> final, 13k", "plan_full_13k", "pool_full_13k")
    for s in ("dev", "test"):
        cmp(f"  same, {s}", "plan_full_13k", "pool_full_13k", split=s)
    cmp("shared without threshold -> final, 13k", "plan_full_13k", "pool_full_norel_13k")
    cmp("shared vector 6 -> final 13k", "plan_full_13k", "pool_Q_vec_6")
    cmp("  same, test", "plan_full_13k", "pool_Q_vec_6", split="test")
    cmp("shared vector 13k -> final 13k", "plan_full_13k", "pool_Q_vec_13k")
    cmp("shared vector 13k -> shared full 13k", "pool_full_13k", "pool_Q_vec_13k")
    cmp("shared vector 6 -> planner full 6", "plan_full_6", "pool_Q_vec_6")
    cmp("ws5: shared full -> final", "ws5_plan_full_13k", "ws5_pool_full_13k")
    cmp("every report searched alone -> final", "plan_full_13k", "each_full_13k")
    cmp("shared full -> every report searched alone", "each_full_13k", "pool_full_13k")
    cmp("code chooses -> planner chooses", "plan_full_13k", "code_full_13k")
    cmp("final without sub-queries -> final", "plan_full_13k", "plan_Qfull_13k")
    cmp("final -> without sub-queries", "plan_Qfull_13k", "plan_full_13k")
    cmp("final -> without planner", "pool_full_13k", "plan_full_13k")
    steps = ["Q_vec", "QS_vec", "QS_hyb", "QS_hyb_rr", "full"]
    for z in ("6", "13k"):
        for s in steps:
            cmp(f"planner against shared, {s}, {z}", f"plan_{s}_{z}", f"pool_{s}_{z}")
        for arm in ("pool", "plan"):
            for a, c in zip(steps, steps[1:]):
                cmp(f"{arm} {z}: {a} -> {c}", f"{arm}_{c}_{z}", f"{arm}_{a}_{z}")
    for z in ("6", "13k"):
        cmp(f"corpus {z}: + sub-queries", f"corpus_QS_vec_{z}", f"corpus_Q_vec_{z}")
        cmp(f"corpus {z}: + rerank", f"corpus_Q_vec_rr_{z}", f"corpus_Q_vec_{z}")
    for t in ("rerank", "budget", "bm25", "doclane", "windows", "r5", "rel", "qlane", "subq_same_tokens"):
        cmp(f"final without {t}", f"abl_{t}", "plan_full_13k")
    for z in (4000, 6000, 8192, 10000, 13000, 16000, 20000):
        cmp(f"curve {z}: shared -> planner", f"curve_plan_{z}", f"curve_pool_{z}")
    cmp("13,000 -> 20,000 tokens", "curve_plan_20000", "curve_plan_13000")
    print("\n## Where an evidence item is lost (items of the 187 questions)")
    for t in ("stage_pool_Q_vec_6", "stage_pool_full_6", "stage_pool_full_13k", "stage_plan_full_6", "abl_budget", "stage_plan_full_13k"):
        if load(t):
            c = collections.Counter(s for x in load(t).values() for s in x["stages"])
            n = sum(c.values())
            print(f"- {t}: n {n}; " + "; ".join(f"{k} {vn(100 * c[k] / n)} %" for k in ("chosen", "cut_by_selection", "below_rerank_head", "not_in_pool")))
    print("\n## By question type (structure)")
    for s in sorted({r["structure"] for r in load("plan_full_13k").values()}):
        out = []
        for t in ("pool_Q_vec_6", "pool_full_13k", "plan_full_13k"):
            v = [r["comp"] for r in load(t).values() if r["structure"] == s]
            out.append(f"{t} {pc(sum(v), len(v))}")
        print(f"- {s}: " + "; ".join(out))

    print("\n# FinanceBench, 150 questions, final chunk store\n\n| cell | all pages | pages and text | 35 multi-page | chunks | tokens | R@6 | R@10 | MRR@10 | nDCG@6 | pairs |\n|---|---|---|---|---|---|---|---|---|---|---|")
    for p in sorted((HERE / "results").glob("fb_*.jsonl")):
        v = list(load(p.stem).values())
        m = lambda f: sum(x[f] for x in v) / 150  # noqa: E731
        mm = [x["comp"] for x in v if x["multi"]]
        print(f"| {p.stem} | {pc(sum(x['comp'] for x in v), 150)} | {pc(sum(x['comp_text'] for x in v), 150)} | {pc(sum(mm), 35)} | {len(v[0]['chunks'])} | {m('tokens'):.0f} | {vn(100 * m('R'))} | {vn(100 * m('R10'))} | {vn(m('MRR10'), 4)} | {vn(m('nDCG'), 4)} | {vn(m('pairs'), 1)} |")
    print(f"\n| | % | diff | 95 % CI | fixed / broken | p |\n{H}")
    for a, b in (("base6", "final"), ("base_same_tokens", "final"), ("base_all_same_tokens", "final"), ("base_same_tokens", "base_sub_same_tokens"), ("base_sub_same_tokens", "base_all_same_tokens"), ("base_same_tokens", "base_all_same_tokens"),
                 ("vec", "vec_sub"), ("vec_sub", "final"), ("vec", "vec_rr"), ("vec", "vec_rr_pure"), ("vec", "hyb"), ("vec_sub", "hyb_sub"), ("final", "final_plus_bm25")):
        cmp(f"{a} -> {b} (pages)", "fb_" + b, "fb_" + a)
        cmp(f"{a} -> {b} (pages and text)", "fb_" + b, "fb_" + a, f="comp_text")

    print("\n# The planner wrong on purpose (_lab/work)")
    W = HERE / "_lab" / "work"
    for b in ("B0", "B1", "B2"):
        for k in ("real", "k3_u0", "k3_u1", "k3_u2", "k3_u3", "k4", "k5"):
            r = [json.loads(x) for x in open(W / f"{b}_{k}.jsonl", encoding="utf-8")]
            v = [bool(x["page"]["comp"]) if "page" in x else bool(x.get("comp")) for x in r if "page" in x or "comp" in x]
            print(f"- {b} {k}: {pc(sum(v), len(v))}")
        z = [json.loads(x) for u in range(4) for x in open(W / f"{b}_k3_u{u}.jsonl", encoding="utf-8")]
        v = [bool(x["page"]["comp"]) if "page" in x else bool(x.get("comp")) for x in z if "page" in x or "comp" in x]
        print(f"- {b} k3, all together (one needed report dropped): {pc(sum(v), len(v))}")
