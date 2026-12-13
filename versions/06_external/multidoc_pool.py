"""Candidate Multi-Doc-2025 questions for phase D of final_eval.md.

Keeps multi-document questions (S3 cross-year, S4 cross-company, S5 both) whose answer has a number and whose question
names a financial metric; drops questions written against an excerpt ("provided text", "does not mention", "what word")
because their gold answer is wrong once the whole 10-K is in the workspace.

Also drops questions that need a filing whose year label is wrong (doc_periods.tsv: label != dei:DocumentFiscalYearFocus).

usage: python -I multidoc_pool.py <multidoc2025_dir>  -> writes <dir>/pool.jsonl and <dir>/pool_docs.tsv
"""
import json, re, sys
from pathlib import Path

ARTEFACT = re.compile(
    r"provided (text|excerpt|content|data|information)|based solely|the excerpt|does not (discuss|mention|provide|include|contain)"
    r"|not (mentioned|provided|discussed|included) in|no (mention|information|data)|table header|the word|which word|what word"
    r"|full title|title of item|referenc|item \d+[a-z]? (is|as) |exact (phrase|wording|language)|quote|truncat", re.I)
METRIC = re.compile(r"revenue|sales|income|margin|eps|earnings|cash|debt|assets|liabilit|equity|dividend|capital expend|capex"
                    r"|expense|cost|profit|ebitda|return on|ratio|growth|share|loan|deposit|tax", re.I)


def mislabelled(periods):
    """Filings whose dataset year label differs from the filing's own dei:DocumentFiscalYearFocus (blank = unknown, kept)."""
    out = set()
    for p in periods:
        tick, year = p["doc"].rsplit("_", 1)
        if p["fy_focus"] and p["fy_focus"] != year:
            out.add((tick, year))
    return out


def keep(r, subsets=("S3", "S4", "S5"), bad_docs=frozenset()) -> bool:
    return (r["subset"] in subsets and not needed_docs(r) & set(bad_docs) and not ARTEFACT.search(r["question"] + " " + r["answer"])
            and bool(re.search(r"\d", r["answer"])) and bool(METRIC.search(r["question"])))


def needed_docs(r):
    return {(c, y) for c in r["companies"] for y in r["years_required"]}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    rows = []
    for split in ("train", "val", "test"):
        for r in json.loads((root / f"{split}.json").read_text(encoding="utf-8")):
            rows.append({**r, "split": split})
    import csv
    periods = list(csv.DictReader((root / "doc_periods.tsv").open(encoding="utf-8"), delimiter="	"))
    bad = mislabelled(periods)
    print("mislabelled filings dropped:", sorted(f"{t}_{y}" for t, y in bad))
    pool = [r for r in rows if keep(r, bad_docs=bad)]
    (root / "pool.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in pool), encoding="utf-8")
    docs = {}
    for r in pool:
        for d in needed_docs(r):
            docs.setdefault(d, set()).add(r["subset"])
    lines = ["ticker\tyear\tsubsets\tquestions"] + [
        f"{c}\t{y}\t{','.join(sorted(s))}\t{sum(1 for r in pool if (c, y) in needed_docs(r))}" for (c, y), s in sorted(docs.items())]
    (root / "pool_docs.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(len(pool), "questions,", len(docs), "documents")
