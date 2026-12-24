"""Runs a set of plans through the production multi-document search (versions/02_multi_doc harness), scoring missing pairs on the remote GPU.
The locked snapshots are only read; new vectors and scores go to work/."""
import asyncio
import json
import os
import pickle
import sys
import time
import logging
from pathlib import Path

os.environ["REMOTE_GPU_URL"] = ""
logging.disable(logging.INFO)
HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
WORK.mkdir(exist_ok=True)
V = Path(r"C:\Users\ThanhDz\Downloads\DATN_Finance\FinAnalyst-AI_production\versions")
sys.path[:0] = [str(V / "02_multi_doc"), str(V)]
import _multi_common as M  # noqa: E402
from _shared.datasets import load_catalog_v2, load_gold_v2, nd  # noqa: E402

QVEC, QWEN = WORK / "qvec.pkl", WORK / "qwen.jsonl"


class Remote(M.RemoteGPUClient):
    """The owner's GPU worker (its address comes from LAB_GPU_URL, never from a file); new vectors are kept in work/."""

    def __init__(self, *_):
        super().__init__(os.environ.get("LAB_GPU_URL", "http://not-set"))

    def embed(self, texts, **_):
        v = super().embed(list(texts), max_length=512, batch_size=32)
        cache = pickle.loads(QVEC.read_bytes()) if QVEC.exists() else {}
        cache.update(zip(texts, v))
        QVEC.write_bytes(pickle.dumps(cache))
        return v


class Vectors(M.QueryVectorStore):
    def __init__(self, snap, **kw):
        super().__init__(snap, **kw)
        for k, v in (pickle.loads(QVEC.read_bytes()) if QVEC.exists() else {}).items():
            self.cache.setdefault(k, v)

    def save_used(self):
        return 0


class Scores(M.QwenScoreStore):
    def __init__(self, snap, *, mode, client, seed_paths, auto_flush):
        super().__init__(QWEN, mode=mode, client=client, seed_paths=(*seed_paths, snap), auto_flush=True)

    def save_subset(self, *_, **__):
        return 0


M.QueryVectorStore, M.QwenScoreStore, M.RemoteGPUClient, M.load_remote_gpu_url = Vectors, Scores, Remote, lambda *_: ""


def gold():
    return load_gold_v2()


def cards():
    return M.production_cards(load_catalog_v2())


def base_plans():
    return {i: (p.get("plan") or []) for i, p in json.loads((M.SNAPSHOTS_DIR / "gold_v2_plans.json").read_text(encoding="utf-8"))["plans"].items()}


def run(tag, plans, *, r5_lane=True, ids=None, trace=None, mode="live"):
    """{question id: row} of `plans` ({id: [{"query", "docs"}]}); the result is kept in work/<tag>.jsonl"""
    f = WORK / f"plans_{tag}.json"
    f.write_text(json.dumps({"plans": {i: {"plan": p} for i, p in plans.items()}}), encoding="utf-8")
    keep = {}
    real = M._pack_row

    def pack(q, *a, **k):
        row = real(q, *a, **k)
        keep[q["financebench_id"]] = row
        return row
    M._pack_row = pack
    t = time.time()
    try:
        asyncio.run(M._run_multidoc(log=M.NullLog(), version_dir=None, version_id=tag, variant="v4_winrank10_chandra", chunk_method="st1024_chandra", mode=mode,
                                    plans_path=f, question_ids=ids, r5_lane=r5_lane, trace=trace))
    finally:
        M._pack_row = real
    (WORK / f"{tag}.jsonl").write_text("\n".join(json.dumps(r) for r in keep.values()), encoding="utf-8")
    print(f"[{tag}] {len(keep)} questions, {time.time() - t:.0f} s", flush=True)
    return keep


def load(tag):
    return {r["id"]: r for r in map(json.loads, (WORK / f"{tag}.jsonl").read_text(encoding="utf-8").splitlines())}


def compare(new, base, name, ids=None):
    k = [i for i in new if i in base and "comp" in new[i].get("page", {}) and (ids is None or i in ids)]
    split = lambda s: [i for i in k if new[i]["split"] == s]  # noqa: E731
    c = lambda rows, xs: sum(rows[i]["page"]["comp"] for i in xs)  # noqa: E731
    up, down = [i for i in k if new[i]["page"]["comp"] and not base[i]["page"]["comp"]], [i for i in k if base[i]["page"]["comp"] and not new[i]["page"]["comp"]]
    d, t = split("dev"), split("test")
    m = lambda f: sum(new[i][f] for i in k) / len(k)  # noqa: E731
    print(f"{name:26} {c(new, k)}/{len(k)} = {100 * c(new, k) / len(k):5.1f} %  +{len(up)}/-{len(down)}  dev {c(new, d)}/{len(d)} (base {c(base, d)})  test {c(new, t)}/{len(t)} (base {c(base, t)})"
          f"  tok {m('ctx_tokens_cl100k'):.0f}  pairs {m('asked_pairs'):.0f}", flush=True)
    return up, down
