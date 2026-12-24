"""Scores the pairs run_store50.py will ask for in large batches, so the GPU is not fed one question at a time. The scores are the same, only the batching differs.
python warm_store50.py count|score shared_Q|shared_QS"""
import json
import sys
import time
mode, arm = sys.argv[1:3]
sys.argv = [sys.argv[0], arm]
import run_store50 as R

b, X = R.b, R.X
from _shared.gpu_client import sha1  # noqa: E402
out = X.HERE / "work" / f"qwen_store_warm_{arm}.jsonl"
b.scores._load_file(out)
b.gold = [q for q in b.gold if not R.tied(q)]
b.scores.mode, b.scores.auto_flush = "probe", False
for turn in range(1, 6):
    b.scores.missing.clear()
    b.reranker.used_pairs.clear()
    b.run("probe", "pool", arm.split("_")[1], scope=R.ALL, write=False, **R.F)
    key = lambda p: (sha1(p[0]), sha1(p[1]))  # noqa: E731
    todo = [p for p in dict.fromkeys(b.reranker.used_pairs) if key(p) in b.scores.missing]
    print(f"round {turn}: {len(todo)} pairs missing of {len(set(b.reranker.used_pairs))}", flush=True)
    if not todo or mode == "count":
        break
    todo.sort(key=lambda p: len(p[1]))  # similar lengths together: less padding
    t = time.time()
    for i in range(0, len(todo), 128):
        part = todo[i:i + 128]
        new = b.scores.client.rerank(part)
        with open(out, "a", encoding="utf-8") as f:
            for p, s in zip(part, new):
                b.scores.scores[key(p)] = s
                f.write(json.dumps({"q": key(p)[0], "h": key(p)[1], "s": s}) + "\n")
        print(f"  {i + len(part)}/{len(todo)}  {(i + len(part)) / (time.time() - t):.1f} pairs/s", flush=True)
