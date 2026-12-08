"""Phase 4 pre-flight: Verify REMOTE_GPU_URL health and stored BGE-M3 embedding parity (cos >= 0.9995).

Checks all 4 reused BGE-M3 chunk embedding matrices against live /embed on 20 random chunks each:
  - st1024 / eval_84
  - st1024_chandra / eval_84
  - st1024 / heldout_50
  - st1024_chandra / heldout_50
Saves _shared/snapshots/embedding_parity.json and exits 1 if any check fails.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _shared.datasets import EMB_AUDIT_DIR, SNAPSHOTS_DIR, load_audit_chunks
from _shared.gpu_client import RemoteGPUClient, load_remote_gpu_url, verify_embedding_parity


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="", help="REMOTE_GPU_URL override")
    ap.add_argument("--n-sample", type=int, default=20)
    ap.add_argument("--threshold", type=float, default=0.9995)
    args = ap.parse_args()

    url = load_remote_gpu_url(args.url)
    client = RemoteGPUClient(url)
    health = client.health()
    print(f"[HEALTH] {url} -> {health}", flush=True)

    targets = [
        ("st1024", "eval_84"),
        ("st1024_chandra", "eval_84"),
        ("st1024", "heldout_50"),
        ("st1024_chandra", "heldout_50"),
    ]
    checks = []
    all_ok = True
    for method, corpus in targets:
        chunks = load_audit_chunks(method, corpus)
        emb_dir = EMB_AUDIT_DIR / method / corpus
        res = verify_embedding_parity(
            emb_dir,
            chunks,
            client,
            n_sample=args.n_sample,
            min_cos_threshold=args.threshold,
        )
        res["method"] = method
        res["corpus"] = corpus
        checks.append(res)
        status = "PASS" if res["passed"] else "FAIL"
        print(
            f"  [{status}] {method:15s} / {corpus:10s} (n={res['n_chunks']:,}): "
            f"min_cos={res['min_cosine']:.6f}, mean_cos={res['mean_cosine']:.6f}",
            flush=True,
        )
        if not res["passed"]:
            all_ok = False

    out = {
        "checked_at": dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).isoformat(timespec="seconds"),
        "remote_url": url,
        "health": health,
        "all_passed": all_ok,
        "checks": checks,
    }
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = SNAPSHOTS_DIR / "embedding_parity.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SAVED] {out_path} (all_passed={all_ok})", flush=True)
    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
