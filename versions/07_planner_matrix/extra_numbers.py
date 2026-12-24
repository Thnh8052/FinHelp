"""Small figures of the thesis that do not come from a cell: tokens of the 2x2 table, the second paper baseline, the worked examples, intervals of the answer rates."""
import json, sys
import numpy as np, tiktoken
from pathlib import Path
import matrix as X
import lab
from _shared.datasets import load_fb150
M, V = lab.M, lab.V
enc = tiktoken.get_encoding("cl100k_base"); n = lambda t: len(enc.encode(t, disallowed_special=())) + 25
gold = load_fb150()
rd = lambda p: [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
W = V/"04_end_to_end/work"
def rule(q, cs):
    ok = []
    for e in q["evidence"]:
        p, need = str(int(e["evidence_page_num"])+1), X._words(e.get("evidence_text") or "")
        ok.append(any(p in c["page_tok"] and (len(need) < 6 and True or 2*len(need & X._words(c["text"])) >= len(need)) for c in cs))
    return all(ok)
G = {g["financebench_id"]: g for g in gold}
for d in ("pymupdf_sliding","pymupdf_structure","production_parser_sliding"):
    ch = {c["chunk_id"]: c for c in rd(W/"stores"/d/"chunks_eval_84.jsonl")}; rows = rd(W/"retrieval"/d/"per_question_R3f.jsonl")
    print(d, "tokens", sum(sum(n(ch[c]["text"]) for c in r["top_chunk_ids"][:6]) for r in rows)/150, "pages", sum(bool(r.get("compl6")) for r in rows), "pages+text", sum(bool(r.get("compl6_page_text")) for r in rows), {k:v for k,v in rows[0].items() if "ompl" in k})
for t in ("financebench_id_03849","financebench_id_06272"):
    for c in ("fb_base6","fb_final"):
        r = X.load(c)[t]; print(t, c, r["comp"], r["tokens"], r["chunks"], r["MRR10"], r["nDCG"])
for t in ("mdg_b04_017","mdg_b19_003","mdg_b14_002"):
    for c in ("stage_pool_Q_vec_6","stage_plan_full_13k","stage_pool_full_13k"):
        r = X.load(c)[t]; print(t, c, r["comp"], r["tokens"], len(r["chunks"]), r["pairs"], r["stages"])
def ci(k, m):
    a = np.zeros(m); a[:k] = 1; x = np.random.default_rng(20261218).integers(0, m, (10000, m)); return np.round(np.percentile(100*a[x].mean(1), [2.5, 97.5]), 2)
for k, m in ((120,150),(180,200),(128,140),(52,60),(300,350),(169,187),(120,129),(49,58),(130,150)): print(k, m, round(100*k/m, 4), ci(k, m))
B = V/"01_single_doc/v0_paper_baselines"
rows = rd(B/"results/per_question_BL2_cp_tok256.jsonl"); print({k: (v if not isinstance(v, list) else v[:2]) for k, v in rows[0].items()})
ch = {c["chunk_id"]: c for c in rd(B/"work/chunks_BL2_cp_tok256.jsonl")}
key = next(k for k in rows[0] if "chunk_ids" in k)
print("BL2 tokens", sum(sum(n(ch[c]["text"]) for c in r[key][:6]) for r in rows)/150, "pages", sum(bool(r["compl6"]) for r in rows), "pages+text", sum(bool(r["compl6_page_text"]) for r in rows))
import report_numbers as RN
RN.cmp("BL2 -> final", X.load("fb_final"), {r["id"]: {"comp": bool(r["compl6"])} for r in rows})
RN.cmp("2x2 structure, sequential reader", *[{r["id"]: {"comp": bool(r["compl6"])} for r in rd(W/"retrieval"/d/"per_question_R3f.jsonl")} for d in ("pymupdf_structure","pymupdf_sliding")])
RN.cmp("2x2 structure, system reader", X.load("fb_final"), {r["id"]: {"comp": bool(r["compl6"])} for r in rd(W/"retrieval/production_parser_sliding/per_question_R3f.jsonl")})
RN.cmp("2x2 structure, system reader, text", {i:{"comp":r["comp_text"]} for i,r in X.load("fb_final").items()}, {r["id"]: {"comp": bool(r["compl6_page_text"])} for r in rd(W/"retrieval/production_parser_sliding/per_question_R3f.jsonl")})
RN.cmp("2x2 structure, sequential reader, text", *[{r["id"]: {"comp": bool(r["compl6_page_text"])} for r in rd(W/"retrieval"/d/"per_question_R3f.jsonl")} for d in ("pymupdf_structure","pymupdf_sliding")])
