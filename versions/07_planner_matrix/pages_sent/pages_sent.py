"""Distinct pages reached by the chunks sent per question (FinanceBench, 150 questions). Input: results/*.jsonl and the two chunk stores. Output: pages_sent.json."""
import json, statistics as st
from pathlib import Path
V = Path(__file__).resolve().parents[2]
rd = lambda p: [json.loads(l) for l in open(p, encoding="utf8")]
base = {c["chunk_id"]: {int(k) for k in (c.get("page_tok") or c.get("source_pages") or [])} for c in rd(V / "01_single_doc/v0_paper_baselines/work/chunks_BL1_fb_lc1024.jsonl")}
final = {c["chunk_id"]: {int(k) for k in (c.get("tokens_per_page") or c["pages"])} for c in rd(V / "_data/outputs/chunking_audit/st1024_chandra/chunks_eval_84.jsonl")}
out = {}
for name, s in (("fb_base6", base), ("fb_base_same_tokens", base), ("fb_base_all_same_tokens", base), ("fb_final", final)):
    r = rd(V / f"07_planner_matrix/results/{name}.jsonl")
    pages = [len(set().union(*[s[c] for c in x["chunks"]])) for x in r]
    out[name] = {"chunks": round(st.mean(len(x["chunks"]) for x in r), 2), "tokens": round(st.mean(x["tokens"] for x in r)), "distinct_pages": round(st.mean(pages), 2), "min": min(pages), "max": max(pages)}
out["chunks_on_more_than_one_page"] = {"base": [sum(len(p) > 1 for p in base.values()), len(base)], "final": [sum(len(p) > 1 for p in final.values()), len(final)]}
(Path(__file__).parent / "pages_sent.json").write_text(json.dumps(out, indent=1), encoding="utf8")
print(json.dumps(out, indent=1))
