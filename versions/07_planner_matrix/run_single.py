"""FinanceBench, one report, final chunk store + the paper baseline given the same tokens and the same techniques: python run_single.py"""
import json
import sys
import matrix as X

import lab  # noqa: E402  (patches the GPU client and the caches)
lab.QWEN = X.HERE / "work" / "qwen_fb.jsonl"  # its own file: the multi-report run writes the other one at the same time
M = lab.M
sys.path.insert(0, str(lab.V / "01_single_doc"))
import _single_common as S  # noqa: E402
from _shared.datasets import load_fb150  # noqa: E402
from _shared.metrics import eval_fb150_rankings  # noqa: E402
import tiktoken  # noqa: E402

np = M.np
enc = tiktoken.get_encoding("cl100k_base")
M.os.chdir(M.BACKEND_DIR)  # the settings read backend/.env
from app.core.config import settings  # noqa: E402
HDR = settings.EXCERPT_HEADER_TOKENS  # the header line each excerpt is sent with, counted as production counts it
gold = load_fb150()
snap = M.SNAPSHOTS_DIR
store = M.QwenScoreStore(snap / "qwen_scores_fb150.jsonl", mode="live", client=M.RemoteGPUClient(""), seed_paths=(M.EXP_DIR / "outputs" / "retrieval_audit" / "cache" / "fb150_qwen_scores.jsonl",), auto_flush=True)


def complete(q, chunks):
    """Second scorer, from appendix B: every evidence page holds >= 30 % of the tokens of one sent chunk of the right report."""
    need = {int(e["evidence_page_num"]) + 1 for e in q["evidence"]}
    got = {int(p) for c in chunks if c["doc_id"].lower().replace("-", "_") == q["doc_name"].lower().replace("-", "_") for p, n in c["page_tok"].items() if n >= 0.3 * sum(c["page_tok"].values())}
    return need <= got


def report(tag, orders, chunks, k, pairs=0):
    _, rows = eval_fb150_rankings(orders, chunks, gold, primary_k=k)
    out = []
    for q, o, r in zip(gold, orders, rows):
        top = [chunks[int(i)] for i in o[:k]]
        out.append({"id": r["id"], "comp": bool(r["compl6"]), "comp_text": bool(r["compl6_page_text"]), "multi": r["n_ev_pages"] >= 2, "chunks": [c["chunk_id"] for c in top],
                    "tokens": sum(len(enc.encode(c["text"], disallowed_special=())) + HDR for c in top), "bge_tokens": sum(c["token_count"] for c in top), "R10": r["strict_R10"], "MRR10": r["MRR10"], "nDCG": r["nDCG6"],
                    "R": r["strict_first_rank"] is not None and r["strict_first_rank"] <= k, "second": complete(q, top), "pairs": pairs})
    bad = [r["id"] for r in out if r["comp"] != r["second"]]
    (X.HERE / "results" / f"fb_{tag}.jsonl").write_text("\n".join(json.dumps(r) for r in out), encoding="utf-8")
    m = lambda f: sum(r[f] for r in out) / len(out)  # noqa: E731
    mm = [r["comp"] for r in out if r["multi"]]
    print(f"{tag:26} {sum(r['comp'] for r in out):3}/150 {100 * m('comp'):5.2f} %  page+text {100 * m('comp_text'):5.2f}  multi {sum(mm)}/{len(mm)}  k {k}  cl100k {m('tokens'):5.0f}  bge {m('bge_tokens'):5.0f}  R@k {100 * m('R'):5.2f}  R@10 {100 * m('R10'):5.2f}"
          f"  MRR {m('MRR10'):.4f}  nDCG {m('nDCG'):.4f}  pairs {pairs:.1f}  scorers differ {len(bad)}", flush=True)
    return out


# ---- the final store
chunks = M.load_audit_chunks("st1024_chandra", "eval_84")
dense, _ = S.load_or_rebuild_audit_dense(M.EMB_AUDIT_DIR / "st1024_chandra" / "eval_84", chunks, rebuild=False, local_out_dir=None, client=None)
qp = S.ensure_fb150_query_vectors(gold, snap / "fb150_subqueries.json", snap / "query_vectors_fb150.pkl", mode="replay")
q_mat, subs = qp["dense"], qp["sub"]
r0 = S.dense_retrieve_orders(dense, chunks, q_mat, gold)
r2 = S.rrf_orders_weighted(dense, chunks, q_mat, subs, gold)
report("vec", r0, chunks, 6)
report("vec_sub", r2, chunks, 6)
pure, fused, st, _ = S.rerank_fb150_stage(r0, chunks, gold, store)
report("vec_rr_pure", pure, chunks, 6, st["rerank_pairs_per_q"]); report("vec_rr", fused, chunks, 6, st["rerank_pairs_per_q"])
pure, fused, st, _ = S.rerank_fb150_stage(r2, chunks, gold, store)
report("vec_sub_rr_pure", pure, chunks, 6, st["rerank_pairs_per_q"]); final = report("final", fused, chunks, 6, st["rerank_pairs_per_q"])

# BM25 added to every search of the one-report path (0.7 / 0.3, as the multi-report path)
from collections import Counter  # noqa: E402
from app.modules.retrieval import hybrid_search as HS  # noqa: E402
from app.modules.retrieval.fusion import rrf_merge  # noqa: E402
by = {}
for i, c in enumerate(chunks):
    by.setdefault(M.nd(c["doc_id"]), []).append(i)
cnt = [Counter(HS._TERM.findall(c["text"].lower())) for c in chunks]


def hybrid(q, vecs, texts):
    idx = np.asarray(by[M.nd(q["doc_name"])])
    out = []
    for v, t in zip(vecs, texts):
        s = 0.7 * HS._z(dense[idx] @ v) + 0.3 * HS._z(HS.bm25_scores(t, [cnt[i] for i in idx]))
        out.append([int(i) for i in idx[np.argsort(-s, kind="stable")]])
    return out


h0, h2 = [], []
for n, q in enumerate(gold):
    sub = subs[q["financebench_id"]]
    ls = hybrid(q, [q_mat[n], *sub["dense"]], [q["question"], *sub["texts"]])
    h0.append(np.asarray(ls[0][:200], dtype=np.int32))
    h2.append(np.asarray(rrf_merge([x[:200] for x in ls], [2.0] + [1.0] * (len(ls) - 1))[:200], dtype=np.int32))
report("hyb", h0, chunks, 6); report("hyb_sub", h2, chunks, 6)
_, fused, st, _ = S.rerank_fb150_stage(h2, chunks, gold, store)
report("final_plus_bm25", fused, chunks, 6, st["rerank_pairs_per_q"])

# ---- the paper baseline (sequential reading, 1,024 characters, bge-base)
work = lab.V / "01_single_doc" / "v0_paper_baselines" / "work"
small = [json.loads(x) for x in open(work / "chunks_BL1_fb_lc1024.jsonl", encoding="utf-8") if x.strip()]
emb = S.embed_bge_base_cached([c["text"] for c in small], [c["chunk_id"] for c in small], work / "emb_BL1_fb_lc1024", force=False)
qb = S.embed_bge_base_cached([g["question"] for g in gold], [g["financebench_id"] for g in gold], work / "emb_queries_bgebase", force=False)
b0 = S.dense_retrieve_orders(emb, small, qb, gold)
report("base6", b0, small, 6)
K = min(range(6, 60), key=lambda k: abs(sum(sum(len(enc.encode(small[int(i)]["text"], disallowed_special=())) + HDR for i in o[:k]) for o in b0) / 150 - sum(r["tokens"] for r in final) / 150))
print("chunks of the baseline for the final configuration's tokens:", K)
report("base_same_tokens", b0, small, K)
texts, ids = [t for g in gold for t in subs[g["financebench_id"]]["texts"]], [f"{g['financebench_id']}_s{j}" for g in gold for j in range(len(subs[g["financebench_id"]]["texts"]))]
sv = S.embed_bge_base_cached(texts, ids, X.HERE / "work" / "emb_subq_bgebase", force=False)
pos = {i: n for n, i in enumerate(ids)}
bsub = {g["financebench_id"]: {"dense": np.stack([sv[pos[f"{g['financebench_id']}_s{j}"]] for j in range(len(subs[g["financebench_id"]]["texts"]))]) if subs[g["financebench_id"]]["texts"] else np.zeros((0, emb.shape[1]))} for g in gold}
b2 = S.rrf_orders_weighted(emb, small, qb, bsub, gold)
report("base_sub_same_tokens", b2, small, K)
# as many tokens go to the reranker as in the final configuration (20 chunks of the final store)
pool = round(20 * np.mean([np.mean([chunks[int(i)]["token_count"] for i in o[:20]]) for o in r2]) / np.mean([np.mean([small[int(i)]["token_count"] for i in o[:60]]) for o in b2]))
print("baseline chunks reranked per question:", pool)
pure, fused, st, _ = S.rerank_fb150_stage(b2, small, gold, store, pool=pool)
report("base_all_same_tokens", fused, small, K, st["rerank_pairs_per_q"]); report("base_all_pure_same_tokens", pure, small, K, st["rerank_pairs_per_q"])
report("base_all_6", fused, small, 6, st["rerank_pairs_per_q"])
