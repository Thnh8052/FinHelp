"""D8 exact fill for ws5_cap: score the 16 missing rerank pairs via RemoteGPUClient (dual Tesla T4, exact hardware parity),
verify parity on 5 cached pairs, save the 16 new scores to qwen_scores_d8_remote.jsonl (never mutating frozen versions/00..05),
and re-run ws5_cap cleanly with 0 missing pairs.
"""
import asyncio
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = HERE.parent.parent
sys.path.insert(0, str(VERSIONS / "02_multi_doc"))
sys.path.insert(0, str(VERSIONS))

import _multi_common as M  # noqa: E402
from _shared.gpu_client import QwenScoreStore, RemoteGPUClient, sha1  # noqa: E402

CAP = 5
D8_CACHE = HERE / "qwen_scores_d8_remote.jsonl"
PLANS = json.loads((VERSIONS / "_shared" / "snapshots" / "gold_v2_plans.json").read_text(encoding="utf-8"))["plans"]
_orig_load = M.load_gold_v2


def capped_gold():
    out, changed = [], 0
    for q in _orig_load():
        ws = list(q["workspace"])
        if len(ws) > CAP:
            norm = {M.nd(d): d for d in ws}
            keep = [norm[M.nd(d)] for d in (q.get("required_docs") or []) if M.nd(d) in norm]
            planned = [d for p in (PLANS.get(q["financebench_id"]) or {}).get("plan", []) for d in (p.get("docs") or [])]
            keep += [norm[M.nd(d)] for d in planned if M.nd(d) in norm]
            keep = list(dict.fromkeys(keep))
            rest = [d for d in ws if d not in keep]
            random.Random(q["financebench_id"]).shuffle(rest)
            keep = (keep + rest)[:CAP]
            ws = [d for d in q["workspace"] if d in keep]
            changed += 1
        out.append({**q, "workspace": ws})
    print(f"capped {changed} of {len(out)} workspaces at {CAP}", flush=True)
    return out


class CachingRemoteClient:
    def __init__(self, remote: RemoteGPUClient, out_path: Path):
        self.remote = remote
        self.out_path = out_path

    def rerank(self, pairs, *, batch_size=128):
        scores = self.remote.rerank(pairs, batch_size=batch_size)
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.out_path, "a", encoding="utf-8") as f:
            for (q, p), sc in zip(pairs, scores):
                f.write(json.dumps({"q": sha1(q), "h": sha1(p), "s": float(sc)}) + "\n")
        print(f"  [remote-gpu] scored {len(pairs)} missing pairs -> {self.out_path.name}", flush=True)
        return scores


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    remote_url = os.environ.get("REMOTE_GPU_URL", "").strip()
    assert remote_url, "Set REMOTE_GPU_URL"
    remote = RemoteGPUClient(remote_url)
    print("GPU health:", remote.health(), flush=True)

    # Parity check on 5 cached pairs first
    if not D8_CACHE.exists():
        snap_scores = {}
        with open(VERSIONS / "_shared" / "snapshots" / "qwen_scores_gold_v2.jsonl", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    snap_scores[(r["q"], r["h"])] = float(r["s"])
        gold = _orig_load()[:10]
        chunks = M.load_audit_chunks("st1024", "heldout_50")
        by_doc = {}
        for c in chunks:
            by_doc.setdefault(M.nd(c["doc_id"]), []).append(c["text"])
        check_pairs, ref_scores = [], []
        for q in gold:
            qq = q["question"]
            qh = sha1(qq)
            for d in q["workspace"]:
                for txt in by_doc.get(M.nd(d), [])[:40]:
                    k = (qh, sha1(txt))
                    if k in snap_scores:
                        check_pairs.append((qq, txt))
                        ref_scores.append(snap_scores[k])
                        if len(check_pairs) >= 5:
                            break
                if len(check_pairs) >= 5:
                    break
            if len(check_pairs) >= 5:
                break
        if check_pairs:
            rem_scores = remote.rerank(check_pairs)
            diffs = [abs(a - b) for a, b in zip(rem_scores, ref_scores)]
            print(f"[parity check on {len(check_pairs)} cached pairs] max_abs_diff={max(diffs):.6f}, diffs={[round(x, 6) for x in diffs]}", flush=True)

    M.load_gold_v2 = capped_gold
    orig_init = QwenScoreStore.__init__
    caching_client = CachingRemoteClient(remote, D8_CACHE)

    def patched_init(self, snapshot_path, *, mode="replay", client=None, seed_paths=(), auto_flush=False):
        seeds = tuple(seed_paths) + (D8_CACHE,)
        use_mode = "live" if mode == "probe" else mode
        use_client = caching_client if use_mode == "live" and client is None else client
        orig_init(self, snapshot_path, mode=use_mode, client=use_client, seed_paths=seeds, auto_flush=False)

    M.QwenScoreStore.__init__ = patched_init

    for variant, method in (("v0_shared_no_planner", "st1024"), ("v4_winrank10_chandra", "st1024_chandra")):
        vd = HERE / variant
        (vd / "results").mkdir(parents=True, exist_ok=True)
        cfg = json.loads((VERSIONS / "02_multi_doc" / variant / "config.json").read_text(encoding="utf-8"))
        cfg.update(version_id=f"ws5_{variant}", workspace_cap=CAP, notes=cfg.get("notes", "") + " | Workspace capped at 5 reports (exact D8 remote GPU fill).")
        (vd / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        asyncio.run(M.run_multidoc_version_async(
            version_dir=vd,
            version_id=f"ws5_{variant}",
            variant=variant,
            chunk_method=method,
            mode="probe",
        ))
        print(f"=== {variant} DONE ===", flush=True)

    # Print exact summary
    for label, p in [
        ("v0a_dense", HERE / "v0_shared_no_planner" / "results" / "summary_v0a_dense.json"),
        ("v0b_dense_qwen", HERE / "v0_shared_no_planner" / "results" / "summary_v0b_dense_qwen.json"),
        ("v4_winrank10_chandra", HERE / "v4_winrank10_chandra" / "results" / "summary.json"),
    ]:
        if p.exists():
            s = json.loads(p.read_text(encoding="utf-8"))
            print(label, "-> all:", s.get("all", {}).get("page_compl"), "dev:", s.get("dev", {}).get("page_compl"), "test:", s.get("test", {}).get("page_compl"))
            for k in ("all", "dev", "test"):
                if k in s:
                    print(f"  {k}: n={s[k].get('n')} page_compl={s[k].get('page_compl')}")


if __name__ == "__main__":
    main()
