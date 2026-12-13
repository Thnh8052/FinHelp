"""Check the full T2-RAGBench reports for the B ladder: does each sampled question's gold page text occur in the PDF, and on which page.

usage: python -I t2_check.py <t2ragbench_dir>   (needs pymupdf)
PDF of a report: <dir>/reports/<subset>/<company>_<year>.pdf. Writes <dir>/reports/check.tsv.
A question counts as found when >= half of 8 probes (40 normalised chars each) from its pre_text+post_text occur on one page.
"""
import json, re, sys
from pathlib import Path
import pymupdf

norm = lambda s: re.sub(r"[^a-z0-9]+", "", str(s).lower())


def probes(text, k=8, w=40):
    n = norm(text)
    if len(n) < w:
        return [n] if n else []
    step = max((len(n) - w) // (k - 1), 1)
    return [n[i:i + w] for i in range(0, len(n) - w + 1, step)][:k]


def probe_text(q):
    """FinQA rows carry pre_text/post_text; TAT-DQA rows only carry context."""
    t = " ".join(str(q.get(k, "")) for k in ("pre_text", "post_text")).strip()
    return t or str(q.get("context", ""))


def best_page(pr, pages):
    hits = [(sum(p in body for p in pr), i + 1) for i, body in enumerate(pages)]
    h, i = max(hits) if hits else (0, 0)
    return (i if pr and h * 2 >= len(pr) else 0), h


if __name__ == "__main__":
    root = Path(sys.argv[1])
    lad = json.loads((root / "sample_ladder.json").read_text())
    out = ["subset\tcompany\tyear\tpdf_pages\tquestions\tfound\tgold_pages"]
    for name in ("FinQA", "TAT-DQA"):
        ids = set(lad["subsets"][name])
        rows = [json.loads(l) for l in (root / f"{name}_test.jsonl").open(encoding="utf-8") if json.loads(l)["id"] in ids]
        reps = {}
        for r in rows:
            reps.setdefault((r["company_name"], r["report_year"]), []).append(r)
        for (c, y), qs in sorted(reps.items()):
            pdf = root / "reports" / name / f"{c}_{y}.pdf"
            if not pdf.exists():
                out.append(f"{name}\t{c}\t{y}\tMISSING\t{len(qs)}\t0\t")
                continue
            pages = [norm(p.get_text()) for p in pymupdf.open(pdf)]
            got = [best_page(probes(probe_text(q)), pages)[0] for q in qs]
            out.append(f"{name}\t{c}\t{y}\t{len(pages)}\t{len(qs)}\t{sum(g > 0 for g in got)}\t{','.join(map(str, sorted(set(g for g in got if g))))}")
    (root / "reports" / "check.tsv").parent.mkdir(exist_ok=True)
    (root / "reports" / "check.tsv").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
