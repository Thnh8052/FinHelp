"""Fixed T2-RAGBench sample for phase B of final_eval.md: N questions per subset, numeric answers only, at most one question per context page.

usage: python -I t2_sample.py <t2ragbench_dir> [n] [seed]   -> writes <dir>/sample.json and <dir>/sample_ladder.json
"""
import json, random, sys
from pathlib import Path


def _numeric(s) -> bool:
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False


def pick(rows, n: int, seed: int):
    """Shuffle contexts with `seed`, take one random numeric question from each of the first n contexts; ids sorted."""
    rng = random.Random(seed)
    by_ctx = {}
    for r in rows:
        if _numeric(r["program_answer"]):
            by_ctx.setdefault(r["context_id"], []).append(r["id"])
    ctxs = sorted(by_ctx)
    if len(ctxs) < n:
        raise ValueError(f"only {len(ctxs)} contexts with a numeric answer, {n} asked")
    rng.shuffle(ctxs)
    return sorted(rng.choice(sorted(by_ctx[c])) for c in ctxs[:n])


def pick_reports(rows, n_reports: int, per_report: int, per_page: int, seed: int, min_q: int = 8):
    """B-ladder sample: shuffle reports (company_name, report_year) with >= min_q numeric questions, take the first
    n_reports; in each, shuffled questions, at most per_page per context page, up to per_report. Ids sorted."""
    rng = random.Random(seed)
    by_rep = {}
    for r in rows:
        if _numeric(r["program_answer"]):
            by_rep.setdefault((r["company_name"], r["report_year"]), []).append((r["id"], r["context_id"]))
    reps = sorted(k for k, v in by_rep.items() if len(v) >= min_q)
    if len(reps) < n_reports:
        raise ValueError(f"only {len(reps)} reports with >= {min_q} numeric questions, {n_reports} asked")
    rng.shuffle(reps)
    out = []
    for k in reps[:n_reports]:
        qs = sorted(by_rep[k])
        rng.shuffle(qs)
        seen, took = {}, []
        for i, c in qs:
            if seen.get(c, 0) < per_page and len(took) < per_report:
                seen[c] = seen.get(c, 0) + 1
                took.append(i)
        out += took
    return sorted(out)


# Reports dropped from the B ladder after sampling (09/12, owner): image-heavy annual reports that cannot be fetched by script.
DROPPED = {"TAT-DQA": {"Woolworths-Limited", "tata-consultancy-services-ltd"}}


def drop_reports(rows, ids, companies):
    """Keep the sampled ids whose report company is not in `companies`; order unchanged."""
    bad = {r["id"] for r in rows if r["company_name"] in companies}
    return [i for i in ids if i not in bad]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261209
    out = {"seed": seed, "n": n, "rule": "numeric program_answer, one question per context_id", "subsets": {}}
    for name in ("FinQA", "TAT-DQA"):
        rows = [json.loads(l) for l in (root / f"{name}_test.jsonl").open(encoding="utf-8")]
        out["subsets"][name] = pick(rows, n, seed)
    (root / "sample.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in out["subsets"].items()})
    lad = {"seed": seed, "rule": "20 reports per subset with >= 8 numeric questions; <= 10 questions per report, <= 3 per page",
           "subsets": {}}
    for name in ("FinQA", "TAT-DQA"):
        rows = [json.loads(l) for l in (root / f"{name}_test.jsonl").open(encoding="utf-8")]
        lad["subsets"][name] = drop_reports(rows, pick_reports(rows, 20, 10, 3, seed), DROPPED.get(name, set()))
    lad["dropped"] = {k: sorted(v) for k, v in DROPPED.items()}
    (root / "sample_ladder.json").write_text(json.dumps(lad, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in lad["subsets"].items()})
