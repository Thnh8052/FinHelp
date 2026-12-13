import json, sys
from pathlib import Path
HERE = Path(r"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/.claude/worktrees/eval-baselines/versions/01_single_doc/v0_paper_baselines")
sys.path.insert(0, str(HERE.parent.parent)); sys.path.insert(0, str(HERE.parent))
from _shared.datasets import load_fb150
from _shared.metrics import eval_fb150_rankings
from _single_common import dense_retrieve_orders, embed_bge_base_cached
gold = load_fb150(); work = HERE / "work"
q = embed_bge_base_cached([g["question"] for g in gold], [g["financebench_id"] for g in gold], work / "emb_queries_bgebase", force=False)
for v in ("BL1_fb_lc1024", "BL2_cp_tok256"):
    chunks = [json.loads(l) for l in open(work / f"chunks_{v}.jsonl", encoding="utf-8") if l.strip()]
    dense = embed_bge_base_cached([c["text"] for c in chunks], [c["chunk_id"] for c in chunks], work / f"emb_{v}", force=False)
    ords = dense_retrieve_orders(dense, chunks, q, gold, store="single", top_n=200)
    for k in (6, 18, 20, 21, 22, 24, 30, 36, 40):
        summ, rows = eval_fb150_rankings(ords, chunks, gold, primary_k=k)
        toks = [sum(chunks[i]["token_count"] for i in o[:k]) for o in ords]
        c = sum(r["compl6"] for r in rows)
        print(v, k, f"compl@k={c}/150={100*c/150:.2f}", f"tokens_mean={sum(toks)/len(toks):.0f}")

# paired comparison: baseline BL1 at k=21 (about the final config's tokens) vs final v3/R3f compl@6
import random
chunks = [json.loads(l) for l in open(work / "chunks_BL1_fb_lc1024.jsonl", encoding="utf-8") if l.strip()]
dense = embed_bge_base_cached([c["text"] for c in chunks], [c["chunk_id"] for c in chunks], work / "emb_BL1_fb_lc1024", force=False)
ords = dense_retrieve_orders(dense, chunks, q, gold, store="single", top_n=200)
_, rows = eval_fb150_rankings(ords, chunks, gold, primary_k=21)
base = {r["id"]: bool(r["compl6"]) for r in rows}
fin = {json.loads(l)["id"]: bool(json.loads(l)["compl6"]) for l in open(HERE.parent / "v3_chandra_final/results/per_question_R3f.jsonl", encoding="utf-8")}
ids = sorted(base); fix = sum(fin[i] and not base[i] for i in ids); brk = sum(base[i] and not fin[i] for i in ids)
d = [int(fin[i]) - int(base[i]) for i in ids]; rng = random.Random(20261130)
bs = sorted(sum(rng.choice(d) for _ in d) / len(d) * 100 for _ in range(10000))
from math import comb
n = fix + brk; p = min(1.0, 2 * sum(comb(n, j) for j in range(0, min(fix, brk) + 1)) / 2 ** n)
print(f"final {sum(fin.values())}/150 vs BL1@21 {sum(base.values())}/150 | +fix {fix} / -brk {brk} | diff {sum(d)/1.5:.2f} pp CI [{bs[249]:.2f}; {bs[9749]:.2f}] | sign p={p:.4f}")
