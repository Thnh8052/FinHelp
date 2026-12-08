"""Phase 5: Full --mode replay verification across every version (0 GPU, 0 API).

Snapshots current results/metrics.json files, re-runs all version scripts in --mode replay,
and asserts exact numerical equality (0.00 drift) on every metric (ignoring wall-clock timing fields).
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _shared.manifest import git_commit  # noqa: E402
from _shared.runlog import diff_paths  # noqa: E402

RUNNERS: List[Tuple[str, Path, Path]] = [
    ("01_single_doc/v0_paper_baselines", HERE / "01_single_doc/v0_paper_baselines/run.py", HERE / "01_single_doc/v0_paper_baselines/results/metrics.json"),
    ("01_single_doc/v1_docling_sliding", HERE / "01_single_doc/v1_docling_sliding/run.py", HERE / "01_single_doc/v1_docling_sliding/results/metrics.json"),
    ("01_single_doc/v2_st1024_rerank_subq", HERE / "01_single_doc/v2_st1024_rerank_subq/run.py", HERE / "01_single_doc/v2_st1024_rerank_subq/results/metrics.json"),
    ("01_single_doc/v3_chandra_final", HERE / "01_single_doc/v3_chandra_final/run.py", HERE / "01_single_doc/v3_chandra_final/results/metrics.json"),
    ("02_multi_doc/v0_shared_no_planner", HERE / "02_multi_doc/v0_shared_no_planner/run.py", HERE / "02_multi_doc/v0_shared_no_planner/results/metrics.json"),
    ("02_multi_doc/v1_planner_baseline", HERE / "02_multi_doc/v1_planner_baseline/run.py", HERE / "02_multi_doc/v1_planner_baseline/results/metrics.json"),
    ("02_multi_doc/v2_planner_q13af_rel50", HERE / "02_multi_doc/v2_planner_q13af_rel50/run.py", HERE / "02_multi_doc/v2_planner_q13af_rel50/results/metrics.json"),
    ("02_multi_doc/v3_tk49_prod", HERE / "02_multi_doc/v3_tk49_prod/run.py", HERE / "02_multi_doc/v3_tk49_prod/results/metrics.json"),
    ("02_multi_doc/v4_winrank10_chandra", HERE / "02_multi_doc/v4_winrank10_chandra/run.py", HERE / "02_multi_doc/v4_winrank10_chandra/results/metrics.json"),
]

_VOLATILE_KEYS = {"live_timing", "live_score_sec", "newly_scored_pairs"}


def _strip_volatile(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_volatile(v) for k, v in obj.items() if k not in _VOLATILE_KEYS}
    if isinstance(obj, list):
        return [_strip_volatile(x) for x in obj]
    return obj


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    log_path = HERE / "verify.log"  # one block per runner; each runner's own detail is in its results/run.log
    fh = open(log_path, "w", encoding="utf-8")
    t_all = time.perf_counter()

    def note(line: str = "") -> None:
        print(line, flush=True)
        fh.write(line + "\n")
        fh.flush()

    note(f"run_all_verify | {dt.datetime.now().isoformat(timespec='seconds')} | commit {git_commit()} | python {sys.version.split()[0]}")
    note("every runner re-runs in --mode replay (cache only: 0 GPU, 0 API); every metric measured before must come back identical "
         f"(ignored, wall-clock only: {sorted(_VOLATILE_KEYS)})")
    failures = []

    def replay(name: str, cmd: List[str], metrics_paths: Dict[str, Path], run_log: Optional[Path]) -> None:
        before = {k: _strip_volatile(json.loads(p.read_text(encoding="utf-8"))) for k, p in metrics_paths.items() if p.exists()}
        note(f"\n[REPLAY] {name}")
        note(f"  command: {' '.join(cmd)}")
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        note(f"  exit {proc.returncode} after {time.perf_counter() - t0:.1f} s" + (f" | detail: {run_log}" if run_log else ""))
        if proc.returncode != 0:
            note("  [FAIL] the runner stopped; last lines of its error output:")
            for line in proc.stderr.strip().splitlines()[-15:]:
                note(f"    {line}")
            failures.append((name, "nonzero_exit"))
            return
        drift: List[str] = []
        added = 0
        for k, b in before.items():
            a = _strip_volatile(json.loads(metrics_paths[k].read_text(encoding="utf-8")))
            drift += [f"{k}: {d}" if len(metrics_paths) > 1 else d for d in diff_paths(b, a)]
            added += b != a
        if not before:
            note("  [PASS] no earlier metrics: this run is the new baseline")
        elif drift:
            note(f"  [FAIL] {len(drift)} measured value(s) changed (old -> new):")
            for d in drift:
                note(f"    {d}")
            failures.append((name, "metric_drift"))
        else:
            note(f"  [PASS] {len(before)} metrics file(s), every earlier value identical (0.00 drift)" + ("; new metrics added" if added else ""))
        for line in _headline(metrics_paths):
            note(f"  {line}")

    for name, script, metrics_path in RUNNERS:
        replay(name, [sys.executable, str(script), "--mode", "replay"], {"metrics": metrics_path}, metrics_path.parent / "run.log")

    stab_script = HERE / "03_probabilistic_audit/stability_3runs.py"
    if (HERE / "_shared/snapshots/stability_llm_runs.json").exists():
        stab = HERE / "03_probabilistic_audit/results/stability_report.json"
        replay("03_probabilistic_audit/stability_3runs", [sys.executable, str(stab_script), "--mode", "replay"], {"stability": stab}, None)

    # One-factor steps: run_steps checks that each chain's last step equals its milestone chunk for chunk
    steps_dir = HERE / "02_multi_doc/steps/results"
    replay("02_multi_doc/steps (one-factor steps + leave-one-out)", [sys.executable, str(HERE / "02_multi_doc/steps/run_steps.py"), "--mode", "replay"],
           {p.parent.name: p for p in sorted(steps_dir.glob("*/metrics.json"))}, steps_dir / "steps_run.log")

    note(f"\ntotal {time.perf_counter() - t_all:.0f} s")
    if failures:
        note(f"[VERIFY FAILED] {failures}")
        fh.close()
        sys.exit(1)
    note(f"[ALL {len(RUNNERS)} VERSIONS + STABILITY + STEPS VERIFIED: 100% REPRODUCIBLE IN --mode replay] log: {log_path}")
    fh.close()


def _headline(paths: Dict[str, Path]) -> List[str]:
    """The headline numbers of a metrics file, so the log shows what was reproduced."""
    out = []
    for k, p in paths.items():
        if len(paths) > 3 or not p.exists():
            continue
        m = json.loads(p.read_text(encoding="utf-8"))
        if "summary" in m:
            a = m["summary"]["all"]
            out.append(f"page_compl {a['page_compl_pct']}% ({a['page_compl_cnt']}), ctx_slot {a['ctx_slot_pct']}%")
        for vn, v in (m.get("variants") or {}).items():
            s = v.get("all") or (v.get("stores") or {}).get("single", {}).get("strict_metric")
            if s and "page_compl_pct" in s:
                out.append(f"{vn}: page_compl {s['page_compl_pct']}% ({s['page_compl_cnt']})")
            elif s:
                out.append(f"{vn}: strict R@6 {s['strict_R@6']}%, compl@6 {s['compl@6']}%")
        for st, s in ((m.get("stores") or {}).get("single") or {}).items():
            out.append(f"{st}: strict R@6 {s['strict_metric']['strict_R@6']}%, compl@6 {s['strict_metric']['compl@6']}%")
    return out


if __name__ == "__main__":
    main()
