"""How often each way of chunking cuts a table, on the same parsed pages (Docling, 84 FinanceBench reports), same 1,024-token limit (BGE-M3 tokens).
fixed    : whole report, windows of 1,024 tokens, no overlap
sliding  : whole report, windows of 1,024 tokens, 128 overlap (the thesis' comparison store)
structure: the production chunker (app.modules.ingestion.chunker)
A table is `cut` when no chunk holds all of it. A row is `headless` when no chunk holds both the row and the table's first (header) line. 0 API, 0 GPU."""
import json, sys
from pathlib import Path
V = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(V), str(V / "01_single_doc"), str(V.parent / "backend")]
import os; os.chdir(V.parent / "backend")
import _single_common as S
from app.modules.ingestion.chunker import FinancialChunkerService, SEP, parse_blocks
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained("BAAI/bge-m3", use_fast=True, local_files_only=True)
SRC = V / "_data/outputs/parsing/1_docling_raw/eval_84"


def tables(md):
    """[(start, end)] character ranges of the lines of each table of a page."""
    out, cur, pos = [], [], 0
    for line in md.split("\n"):
        if line.startswith("|"):
            cur.append((pos, pos + len(line)))
        elif cur:
            out.append(cur); cur = []
        pos += len(line) + 1
    return out + ([cur] if cur else [])


def measure():
    R = {k: dict(tables=0, cut=0, headless_tables=0, rows=0, headless_rows=0) for k in ("fixed", "sliding", "structure")}
    over = two_head = cut_caption = 0
    for doc, pages in S._doc_pages(SRC):
        base, T = 0, []
        for pn, md in pages:
            if not md.strip():
                continue
            enc = tok(md, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
            starts = [a for a, _ in enc]
            import bisect
            for t in tables(md):
                if len(t) < 3:
                    continue
                rng = [(base + bisect.bisect_right(starts, a) - 1, base + bisect.bisect_left(starts, b)) for a, b in t]
                T.append((pn, md, t, rng))
            base += len(enc)
        for name, step in (("fixed", 1024), ("sliding", 896)):
            r = R[name]
            for pn, md, t, rng in T:
                whole = lambda a, b: any(s <= a and b <= s + 1024 for s in range(max(0, (b - 1024) // step * step), a + 1, step))
                rows = [x for i, x in enumerate(rng) if i and not SEP.match(md[t[i][0]:t[i][1]])]
                bad = sum(not whole(rng[0][0], b) for a, b in rows)
                r["tables"] += 1; r["rows"] += len(rows)
                r["cut"] += not whole(rng[0][0], rng[-1][1]); r["headless_tables"] += bad > 0; r["headless_rows"] += bad
        chunks = {}
        for c in FinancialChunkerService.chunk_document("n", doc, [{"page_number": p, "text": m} for p, m in pages], size=1024):
            chunks.setdefault(c.page, []).append(c.content.split("\n"))
        r = R["structure"]
        for pn, md, t, rng in T:
            lines = [md[a:b] for a, b in t]
            rows = [l for i, l in enumerate(lines) if i and not SEP.match(l)]
            sets = [set(c) for c in chunks[pn]]
            bad = sum(not any(lines[0] in c and l in c for c in sets) for l in rows)
            cut = not any(all(l in c for l in lines) for c in sets)
            r["tables"] += 1; r["rows"] += len(rows); r["cut"] += cut; r["headless_tables"] += bad > 0; r["headless_rows"] += bad
            over += rng[-1][1] - rng[0][0] > 1024
    return R, over


if __name__ == "__main__":
    R, over = measure()
    for k, r in R.items():
        r["cut_pct"] = round(100 * r["cut"] / r["tables"], 2); r["headless_table_pct"] = round(100 * r["headless_tables"] / r["tables"], 2)
        r["headless_row_pct"] = round(100 * r["headless_rows"] / r["rows"], 2)
        print(k, r)
    print("tables longer than 1,024 tokens:", over)
    (Path(__file__).parent / "table_cuts.json").write_text(json.dumps({"by_method": R, "tables_over_1024_tokens": over}, indent=1), encoding="utf8")
