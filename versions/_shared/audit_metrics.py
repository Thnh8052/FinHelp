"""Independent audit of versions/_shared/metrics.py on the stored data (written separately from metrics.py, 04/12/2026). Read-only.
Run from FinAnalyst-AI_production/: backend/.venv/Scripts/python.exe versions/_shared/audit_metrics.py > versions/_shared/results/audit_metrics.log"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

V = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(V))
from _shared.datasets import load_fb150, load_gold_v2, load_chunks_jsonl, nd  # noqa: E402

PP84 = V / "_data/outputs/parsing_report/audit_b5_2026-11-25/pp/eval_84"
PP50 = V / "_data/outputs/parsing_report/audit_b5_2026-11-25/pp/heldout_50"
PYM = V / "01_single_doc/v0_paper_baselines/work/parsed_pymupdf"
WRE = re.compile(r"[a-z0-9$%.\-]+")


def toks(t):  # own tokeniser, same idea as metrics.wtoks but written separately
    out = set()
    for w in WRE.findall(str(t or "").lower().replace(",", " ").replace("|", " ")):
        w2 = w.strip(".-")
        if len(w2) >= 2 and (any(c.isdigit() for c in w) or len(w) >= 5):
            out.add(w2)
    return out


def page_text(root, doc, p):
    for name in (f"page_{p:03d}.md", f"page_{p}.md", f"page_{p:04d}.md"):
        f = root / doc / "pages" / name
        if f.exists():
            return f.read_text(encoding="utf-8")
    return None


def doc_dir(root, doc):
    m = {nd(d.name): d.name for d in root.iterdir() if d.is_dir()}
    return m.get(nd(doc))


print("=" * 20, "A. page numbering (evidence_page_num + 1 == page file?)")
fb, g2 = load_fb150(), load_gold_v2()
for label, root, items in [
    ("FB150 / Docling pp", PP84, [(q["doc_name"], e) for q in fb for e in q["evidence"]]),
    ("FB150 / PyMuPDF", PYM, [(q["doc_name"], e) for q in fb for e in q["evidence"]]),
    ("Gold v2 / Docling pp", PP50, [(e["doc_name"], e) for q in g2 for e in (q.get("evidence") or []) if "evidence_page_num" in e]),
]:
    best = Counter()
    for doc, e in items:
        d = doc_dir(root, doc)
        et = toks(e.get("evidence_text"))
        if not d or len(et) < 6:
            best["skipped(no doc or <6 tokens)"] += 1
            continue
        p0 = int(e["evidence_page_num"])
        scores = {}
        for off in (-1, 0, 1, 2):
            t = page_text(root, d, p0 + off)
            scores[off] = len(et & toks(t)) / len(et) if t else -1
        top = max(scores, key=scores.get)
        best[f"best offset {top:+d}" if scores[top] >= 0.5 else "no page >= 50%"] += 1
    print(f"  {label}: {dict(best)}   (offset +1 = page_num+1 is the file page)")

print("=" * 20, "B. chunk store integrity")
STORES = {
    "BL1 (PyMuPDF, 1024 chars)": V / "01_single_doc/v0_paper_baselines/work/chunks_BL1_fb_lc1024.jsonl",
    "BL2 (PyMuPDF, 256 tok)": V / "01_single_doc/v0_paper_baselines/work/chunks_BL2_cp_tok256.jsonl",
    "L1 (Docling raw, 256 tok)": V / "01_single_doc/v1_docling_sliding/work/chunks_L1_docraw_tok256.jsonl",
    "L2/L3 (Docling raw, sliding 1024/128)": V / "01_single_doc/v1_docling_sliding/work/chunks_L23_docraw_s1024.jsonl",
    "st1024 eval_84": V / "_data/outputs/chunking_audit/st1024/chunks_eval_84.jsonl",
    "st1024_chandra eval_84": V / "_data/outputs/chunking_audit/st1024_chandra/chunks_eval_84.jsonl",
    "st1024 heldout_50": V / "_data/outputs/chunking_audit/st1024/chunks_heldout_50.jsonl",
    "st1024_chandra heldout_50": V / "_data/outputs/chunking_audit/st1024_chandra/chunks_heldout_50.jsonl",
}
cache = {}
for name, path in STORES.items():
    ch = load_chunks_jsonl(path)
    cache[name] = {c["chunk_id"]: c for c in ch}
    no_pt = sum(1 for c in ch if not c["page_tok"])
    mism = sum(1 for c in ch if c["page_tok"] and sorted(int(k) for k in c["page_tok"]) != sorted(c["source_pages"]))
    multi = sum(1 for c in ch if len(c["source_pages"]) > 1)
    dup = len(ch) - len(cache[name])
    print(f"  {name}: {len(ch)} chunks, no page_tok {no_pt}, page_tok/source_pages mismatch {mism}, multi-page {multi} ({100*multi/len(ch):.1f}%), duplicate ids {dup}")

print("=" * 20, "C. FB150 completeness@6 under four page rules")
CFG = [
    ("BL1 paper baseline", V / "01_single_doc/v0_paper_baselines/results/per_question_BL1_fb_lc1024.jsonl", "BL1 (PyMuPDF, 1024 chars)"),
    ("BL2 256 tok", V / "01_single_doc/v0_paper_baselines/results/per_question_BL2_cp_tok256.jsonl", "BL2 (PyMuPDF, 256 tok)"),
    ("L3 sliding 1024/128", V / "01_single_doc/v1_docling_sliding/results/per_question_L3_docraw_s1024_bgem3.jsonl", "L2/L3 (Docling raw, sliding 1024/128)"),
    ("v2 R0 st1024", V / "01_single_doc/v2_st1024_rerank_subq/results/per_question_R0.jsonl", "st1024 eval_84"),
    ("v2 R3f", V / "01_single_doc/v2_st1024_rerank_subq/results/per_question_R3f.jsonl", "st1024 eval_84"),
    ("v3 R3f (final)", V / "01_single_doc/v3_chandra_final/results/per_question_R3f.jsonl", "st1024_chandra eval_84"),
]
fbq = {q["financebench_id"]: q for q in fb}


def strict_pages(c, doc, evp):  # own re-implementation of the 30 % share rule
    if nd(c["doc_id"]) != nd(doc):
        return set()
    pt = c["page_tok"]
    tot = max(1, sum(pt.values()))
    return {int(p) for p, v in pt.items() if int(p) in evp and v / tot >= 0.30}


for label, f, store in CFG:
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    S = cache[store]
    res = Counter()
    recompute_diff = 0
    strict_miss_content_hit = 0
    for r in rows:
        q = fbq[r["id"]]
        evp = {int(e["evidence_page_num"]) + 1 for e in q["evidence"]}
        top = [S[i] for i in r["top_chunk_ids"][:6]]
        same = [c for c in top if nd(c["doc_id"]) == nd(q["doc_name"])]
        ev_by_page = defaultdict(set)
        for e in q["evidence"]:
            ev_by_page[int(e["evidence_page_num"]) + 1] |= toks(e.get("evidence_text"))
        cov = {"strict": set(), "any_overlap": set(), "content": set(), "text_only": set()}
        for c in same:
            cov["strict"] |= strict_pages(c, q["doc_name"], evp)
            ct = toks(c["text"])
            for p in evp:
                on_page = str(p) in c["page_tok"]
                et = ev_by_page[p]
                has_text = (len(et & ct) / len(et) >= 0.5) if len(et) >= 6 else True
                if on_page:
                    cov["any_overlap"].add(p)
                if on_page and has_text:
                    cov["content"].add(p)
                if len(et) >= 6 and len(et & ct) / len(et) >= 0.5:
                    cov["text_only"].add(p)
        for k, s in cov.items():
            res[k] += int(bool(evp) and evp <= s)
        if (bool(evp) and evp <= cov["strict"]) != bool(r["compl6"]):
            recompute_diff += 1
        if not (evp <= cov["strict"]) and evp <= cov["content"]:
            strict_miss_content_hit += 1
    n = len(rows)
    print(f"  {label:22s} strict {100*res['strict']/n:5.1f} | any page {100*res['any_overlap']/n:5.1f} | page+text {100*res['content']/n:5.1f} | text only {100*res['text_only']/n:5.1f}"
          f" | strict misses although page+text present: {strict_miss_content_hit} | my strict != stored compl6: {recompute_diff}")

print("=" * 20, "D. Gold v2 page completeness recomputed independently")
g2q = {q["financebench_id"]: q for q in g2}
for label, f, store in [
    ("v0a dense", V / "02_multi_doc/v0_shared_no_planner/old/results/per_question_v0a_dense.jsonl", "st1024 heldout_50"),
    ("v3", V / "02_multi_doc/v3_tk49_prod/results/per_question.jsonl", "st1024 heldout_50"),
    ("v4", V / "02_multi_doc/v4_winrank10_chandra/results/per_question.jsonl", "st1024_chandra heldout_50"),
]:
    rows = [json.loads(l) for l in open(f, encoding="utf-8")]
    S = cache[store]
    Snd = {}
    for c in S.values():
        Snd[c["chunk_id"]] = c
    diff = scored = ok = missing_ids = 0
    for r in rows:
        if "page" not in r:
            continue
        scored += 1
        q = g2q[r["id"]]
        chosen = []
        for cid in r["chunks"]:
            if cid in Snd:
                chosen.append(Snd[cid])
            else:
                missing_ids += 1
        prim = [e for e in q["evidence"] if "evidence_page_num" in e and e.get("is_primary", True)] or [e for e in q["evidence"] if "evidence_page_num" in e]
        allok = True
        for e in prim:
            d, p, et = nd(e["doc_name"]), int(e["evidence_page_num"]) + 1, toks(e.get("evidence_text"))
            hit = False
            for c in chosen:
                if nd(c["doc_id"]) != d or str(p) not in c["page_tok"]:
                    continue
                if len(et) < 6 or len(et & toks(c["text"])) / len(et) >= 0.5:
                    hit = True
                    break
            allok &= hit
        ok += allok
        diff += int(allok != r["page"]["comp"])
    print(f"  {label}: mine {ok}/{scored}, differs from stored on {diff} questions, chosen ids not in store {missing_ids}")

print("=" * 20, "E. gold data facts")
print("  FB150 evidence items without text:", sum(1 for q in fb for e in q["evidence"] if not (e.get("evidence_text") or "").strip()),
      "| questions with 2+ evidence pages:", sum(1 for q in fb if len({e['evidence_page_num'] for e in q['evidence']}) >= 2),
      "| evidence items with <6 distinctive tokens:", sum(1 for q in fb for e in q["evidence"] if len(toks(e.get("evidence_text"))) < 6))
ev2 = [e for q in g2 for e in (q.get("evidence") or []) if "evidence_page_num" in e]
print("  Gold v2 evidence items:", len(ev2), "| primary:", sum(1 for e in ev2 if e.get("is_primary", True)),
      "| <6 distinctive tokens (page-only check):", sum(1 for e in ev2 if len(toks(e.get("evidence_text"))) < 6))
bad_req = sum(1 for q in g2 if any(nd(e["doc_name"]) not in {nd(d) for d in (q.get("required_docs") or [])} for e in (q.get("evidence") or []) if "evidence_page_num" in e and e.get("is_primary", True)))
print("  Gold v2 questions whose primary evidence doc is not in required_docs:", bad_req)
