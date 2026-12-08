"""Remote GPU client (/embed, /rerank), Qwen score snapshot store (replay/live), and parity checks."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import requests

from .datasets import BACKEND_DIR, load_l2_dense

ENV_FILE = BACKEND_DIR / ".env"


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def load_remote_gpu_url(explicit: str = "") -> str:
    if explicit:
        return explicit.rstrip("/")
    env_url = os.environ.get("REMOTE_GPU_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("REMOTE_GPU_URL="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val.rstrip("/")
    raise RuntimeError("REMOTE_GPU_URL not found in environment or backend/.env")


class RemoteGPUClient:
    def __init__(self, url: str):
        self.url = url.rstrip("/")

    def health(self, timeout: float = 15.0) -> Dict:
        resp = requests.get(f"{self.url}/health", timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    def embed(self, texts: Sequence[str], *, max_length: int = 1280, batch_size: int = 32, max_retries: int = 6) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1024), dtype=np.float32)
        parts: List[np.ndarray] = []
        ep = f"{self.url}/embed"
        for i in range(0, len(texts), batch_size):
            batch = list(texts[i:i + batch_size])
            payload = {"texts": batch, "max_length": max_length, "batch_size": len(batch), "return_sparse": False}
            arr = None
            for attempt in range(1, max_retries + 1):
                try:
                    resp = requests.post(ep, json=payload, timeout=180)
                    if resp.status_code == 200:
                        arr = np.asarray(resp.json()["dense"], dtype=np.float32)
                        break
                    print(f"  [!] /embed HTTP {resp.status_code}: {resp.text[:120]} ({attempt}/{max_retries})", flush=True)
                except Exception as exc:
                    print(f"  [!] /embed {type(exc).__name__}: {str(exc)[:100]} ({attempt}/{max_retries})", flush=True)
                time.sleep(min(15, 2 * attempt))
            if arr is None:
                raise RuntimeError("Remote /embed failed after retries")
            norms = np.maximum(np.linalg.norm(arr, axis=1, keepdims=True), 1e-12)
            parts.append((arr / norms).astype(np.float32))
        return np.concatenate(parts, axis=0)

    def rerank(self, pairs: Sequence[Tuple[str, str]], *, batch_size: int = 128, max_retries: int = 6) -> List[float]:
        if not pairs:
            return []
        out: List[float] = []
        ep = f"{self.url}/rerank"
        for i in range(0, len(pairs), batch_size):
            batch = [[q, p] for q, p in pairs[i:i + batch_size]]
            scores = None
            for attempt in range(1, max_retries + 1):
                try:
                    resp = requests.post(ep, json={"pairs": batch}, timeout=240)
                    if resp.status_code == 200:
                        scores = [float(x) for x in resp.json()["scores"]]
                        break
                    print(f"  [!] /rerank HTTP {resp.status_code}: {resp.text[:120]} ({attempt}/{max_retries})", flush=True)
                except Exception as exc:
                    print(f"  [!] /rerank {type(exc).__name__}: {str(exc)[:100]} ({attempt}/{max_retries})", flush=True)
                time.sleep(min(15, 2 * attempt))
            if scores is None:
                raise RuntimeError("Remote /rerank failed after retries")
            out.extend(scores)
        return out


class QwenScoreStore:
    """Deterministic score cache supporting strict --mode replay (0 GPU) and --mode live."""

    def __init__(
        self,
        snapshot_path: Path,
        *,
        mode: str = "replay",
        client: RemoteGPUClient | None = None,
        seed_paths: Sequence[Path] = (),
        auto_flush: bool = False,
    ):
        # "probe": read the seeds like live, but count a missing pair (scored 0.0 for this run only) instead of calling the GPU
        assert mode in ("replay", "live", "probe")
        self.snapshot_path = snapshot_path
        self.mode = mode
        self.client = client
        self.auto_flush = auto_flush and (mode == "live")
        self._lock = threading.Lock()
        self.scores: Dict[Tuple[str, str], float] = {}
        self.missing: set = set()
        self.hits = 0  # pairs answered from the cache (snapshot + seeds)
        self.scored_live = 0  # pairs scored on the GPU in this run
        self._load_file(snapshot_path)
        self.in_snapshot = len(self.scores)  # pairs in the locked snapshot
        if mode in ("live", "probe"):
            for sp in seed_paths:
                if sp.exists() and sp != snapshot_path:
                    self._load_file(sp)
        self.loaded = len(self.scores)  # snapshot + historical caches (live / probe only)

    def _load_file(self, path: Path) -> None:
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                    self.scores[(r["q"], r["h"])] = float(r["s"])
                except (ValueError, KeyError):
                    continue

    def ensure_pairs(self, pairs: Sequence[Tuple[str, str]], *, batch_size: int = 128, force_live: bool = False) -> Tuple[int, float]:
        """Score missing (or all if force_live) pairs. In replay mode, raises RuntimeError on any missing pair."""
        todo: List[Tuple[Tuple[str, str], Tuple[str, str]]] = []
        seen = set()
        with self._lock:
            for q, p in pairs:
                k = (sha1(q), sha1(p))
                if k in seen:
                    continue
                if force_live or k not in self.scores:
                    seen.add(k)
                    todo.append((k, (q, p)))
                else:
                    seen.add(k)
                    self.hits += 1

        if not todo:
            return 0, 0.0
        if self.mode == "probe":
            with self._lock:
                for k, _ in todo:
                    self.missing.add(k)
                    self.scores[k] = 0.0
            return len(todo), 0.0
        if self.mode == "replay":
            raise RuntimeError(
                f"Replay snapshot missing {len(todo)} Qwen3 rerank pairs in {self.snapshot_path}. "
                "Run with --mode live --save-snapshot first."
            )
        if self.client is None:
            raise RuntimeError("RemoteGPUClient required for live reranking")

        t0 = time.perf_counter()
        raw_pairs = [qp for _, qp in todo]
        scores = self.client.rerank(raw_pairs, batch_size=batch_size)
        self.scored_live += len(raw_pairs)
        with self._lock:
            for (k, _), sc in zip(todo, scores):
                self.scores[k] = sc
            if self.auto_flush:
                self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
                with open(self.snapshot_path, "a", encoding="utf-8") as f:
                    for (qh, ph), sc in zip((k for k, _ in todo), scores):
                        f.write(json.dumps({"q": qh, "h": ph, "s": sc}) + "\n")
        dur = round(time.perf_counter() - t0, 2)
        return len(todo), dur

    def get(self, q: str, p: str) -> float:
        k = (sha1(q), sha1(p))
        with self._lock:
            if k not in self.scores:
                raise KeyError(f"Missing Qwen score for pair hash {k}")
            return self.scores[k]

    def save_subset(self, pairs: Sequence[Tuple[str, str]], out_path: Path | None = None) -> int:
        """Persist exact scores needed for `pairs` so --mode replay is self-contained and compact."""
        target = out_path or self.snapshot_path
        target.parent.mkdir(parents=True, exist_ok=True)
        existing: Dict[Tuple[str, str], float] = {}
        if target.exists():
            with open(target, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        existing[(r["q"], r["h"])] = float(r["s"])
        for q, p in pairs:
            k = (sha1(q), sha1(p))
            if k in self.scores:
                existing[k] = self.scores[k]
        with open(target, "w", encoding="utf-8") as f:
            for (qh, ph), sc in sorted(existing.items()):
                f.write(json.dumps({"q": qh, "h": ph, "s": sc}) + "\n")
        return len(existing)


def verify_embedding_parity(
    emb_dir: Path,
    chunks: Sequence[Dict],
    client: RemoteGPUClient,
    *,
    n_sample: int = 20,
    seed: int = 20261130,
    min_cos_threshold: float = 0.9995,
) -> Dict:
    """Check stored BGE-M3 chunk embeddings against live REMOTE_GPU_URL /embed on random chunks."""
    mat, ids = load_l2_dense(emb_dir)
    chunk_ids = [c["chunk_id"] for c in chunks]
    assert ids == chunk_ids, f"chunk_ids mismatch in {emb_dir}: {len(ids)} vs {len(chunk_ids)}"
    rng = np.random.default_rng(seed)
    sample_idx = sorted(int(i) for i in rng.choice(len(chunks), size=min(n_sample, len(chunks)), replace=False))
    texts = [chunks[i]["text"] for i in sample_idx]
    live_vecs = client.embed(texts, max_length=1280, batch_size=len(texts))
    cosines = [float(np.dot(mat[i], lv)) for i, lv in zip(sample_idx, live_vecs)]
    min_cos = float(min(cosines))
    mean_cos = float(np.mean(cosines))
    return {
        "emb_dir": str(emb_dir),
        "n_chunks": len(chunks),
        "n_sample": len(sample_idx),
        "min_cosine": round(min_cos, 6),
        "mean_cosine": round(mean_cos, 6),
        "passed": min_cos >= min_cos_threshold,
        "threshold": min_cos_threshold,
    }


def load_or_rebuild_audit_dense(
    audit_emb_dir: Path,
    chunks: Sequence[Dict],
    *,
    rebuild: bool = False,
    local_out_dir: Path | None = None,
    client: RemoteGPUClient | None = None,
    shard_size: int = 1000,
) -> Tuple[np.ndarray, Path]:
    """Load canonical BGE-M3 chunk vectors, or rebuild fresh from 0 into `local_out_dir` (--rebuild-embeddings)."""
    if not rebuild:
        if local_out_dir and (local_out_dir / "dense.npy").exists() and (local_out_dir / "chunk_ids.json").exists():
            mat, ids = load_l2_dense(local_out_dir)
            if ids == [c["chunk_id"] for c in chunks]:
                return mat, local_out_dir
        mat, ids = load_l2_dense(audit_emb_dir)
        assert ids == [c["chunk_id"] for c in chunks], f"Embedding IDs mismatch in {audit_emb_dir}"
        return mat, audit_emb_dir

    if client is None or local_out_dir is None:
        raise RuntimeError("--rebuild-embeddings requires --mode live (RemoteGPUClient) and a local work dir")

    local_out_dir.mkdir(parents=True, exist_ok=True)
    texts = [c["text"] for c in chunks]
    cids = [c["chunk_id"] for c in chunks]
    parts: List[np.ndarray] = []
    t0 = time.perf_counter()
    for s0 in range(0, len(texts), shard_size):
        s1 = min(s0 + shard_size, len(texts))
        sf = local_out_dir / f"shard_{s0:06d}.npy"
        if sf.exists():
            arr = np.load(sf)
            if len(arr) == s1 - s0:
                parts.append(arr)
                continue
        arr = client.embed(texts[s0:s1], max_length=1280, batch_size=32).astype(np.float16)
        np.save(sf, arr)
        parts.append(arr)
        print(f"  [rebuild BGE-M3] {s1:,}/{len(texts):,} ({100*s1/len(texts):.1f}%) elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    full = np.concatenate(parts, axis=0)
    np.save(local_out_dir / "dense.npy", full)
    (local_out_dir / "chunk_ids.json").write_text(json.dumps(cids, ensure_ascii=False), encoding="utf-8")
    for sf in local_out_dir.glob("shard_*.npy"):
        sf.unlink()
    mat, _ = load_l2_dense(local_out_dir)
    return mat, local_out_dir
