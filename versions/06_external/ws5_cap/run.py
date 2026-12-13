"""Multi-doc baselines with the product's limit of 5 documents per notebook (owner's request 11/12/2026).

The gold v2 questions sit in workspaces of 2 to 9 reports (127 of 200 have more than 5). The product allows at most 5 documents in a
notebook, so this run caps every workspace at 5 and re-runs, from the stored caches only (no API call, no GPU):
  - v0_shared_no_planner: v0a (dense, 6 chunks) and v0b (dense + Qwen3) on the capped workspace;
  - v4_winrank10_chandra: the production configuration with the same stored plans, as a check that the cap does not change it.
Cap rule, the same for every variant: keep the required reports, then the reports the stored plan names, then fill the free slots
from the rest of the workspace in an order shuffled with the question id as seed (deterministic).
Mode "probe": a rerank pair missing from the caches is scored 0.0 and counted in the run log, so the log says whether v0b is exact.
Frozen folders (00..05) are only read; results go to 06_external/ws5_cap/<variant>/results/.
"""
import asyncio
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = HERE.parent.parent
sys.path.insert(0, str(VERSIONS / "02_multi_doc"))
sys.path.insert(0, str(VERSIONS))

import _multi_common as M  # noqa: E402

CAP = 5
_load = M.load_gold_v2
PLANS = json.loads((VERSIONS / "_shared" / "snapshots" / "gold_v2_plans.json").read_text(encoding="utf-8"))["plans"]


def capped_gold():
    out, changed = [], 0
    for q in _load():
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
            ws = [d for d in q["workspace"] if d in keep]  # original order
            changed += 1
        out.append({**q, "workspace": ws})
    print(f"capped {changed} of {len(out)} workspaces at {CAP}", flush=True)
    return out


M.load_gold_v2 = capped_gold

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for variant, method in (("v0_shared_no_planner", "st1024"), ("v4_winrank10_chandra", "st1024_chandra")):
        vd = HERE / variant
        (vd / "results").mkdir(parents=True, exist_ok=True)
        cfg = json.loads((VERSIONS / "02_multi_doc" / variant / "config.json").read_text(encoding="utf-8"))
        cfg.update(version_id=f"ws5_{variant}", workspace_cap=CAP, notes=cfg.get("notes", "") + " | Workspace capped at 5 reports (run.py).")
        (vd / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
        asyncio.run(M.run_multidoc_version_async(version_dir=vd, version_id=f"ws5_{variant}", variant=variant,
                                                 chunk_method=method, mode="probe"))
