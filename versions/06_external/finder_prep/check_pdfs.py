"""Check each downloaded FinDER PDF: pages, text-less pages, and how many references of its questions appear in the PDF text.

usage: python check_pdfs.py <finder_dir>
A reference counts as found when >= half of its 40-char probes occur in the normalised PDF text.
"""
import os, re, sys, json
import pandas as pd
import pymupdf

root = sys.argv[1]
norm = lambda s: re.sub(r"[^a-z0-9]+", "", s.lower())
d = pd.read_parquet(os.path.join(root, "train.parquet")).set_index("_id")
m = pd.read_csv(os.path.join(root, "map.csv"))
m = m[m.ticker.notna() & ~m.ambiguous]


def ref_found(ref, body):
    n = norm(ref)
    if len(n) < 40:
        return n in body
    step = max((len(n) - 40) // 7, 1)
    probes = [n[i:i + 40] for i in range(0, len(n) - 39, step)][:8]
    return sum(p in body for p in probes) * 2 >= len(probes)


out = []
for t in sorted(os.listdir(os.path.join(root, "pdf"))):
    path = os.path.join(root, "pdf", t, t + ".pdf")
    if not os.path.exists(path):
        continue
    doc = pymupdf.open(path)
    pages = [p.get_text() for p in doc]
    body = norm(" ".join(pages))
    rows = m[m.ticker == t]
    q_all = q_any = refs = found = 0
    for qid in rows._id:
        res = [ref_found(r, body) for r in d.loc[qid, "references"]]
        refs += len(res); found += sum(res)
        q_all += all(res); q_any += any(res)
    out.append({"ticker": t, "pages": len(pages),
                "textless_pages": sum(len(p.strip()) < 50 for p in pages),
                "questions": len(rows), "q_all_refs": q_all, "q_any_ref": q_any,
                "refs": refs, "refs_found": found})
print(pd.DataFrame(out).to_string(index=False))
