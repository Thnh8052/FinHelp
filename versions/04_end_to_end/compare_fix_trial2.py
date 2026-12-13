"""Ranking questions over figures printed in different scales (Pfizer FY2021 acquisitions: $11.2 billion, $2.0 billion, $322 million), asked
on the stored excerpts of financebench_id_02416: 'fixed' swaps in the scale-aware compare of fix/compare-units, 'old' keeps the tag's compare.
  python compare_fix_trial2.py . <fix worktree>/backend/app/modules/generation/calculator.py   (PAID, about 0.012 USD)"""
import importlib.util, json, sys
from pathlib import Path
E2E = Path(sys.argv[1]).resolve(); FIX = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(E2E))
import run_e2e as R
e2e = R.e2e; R.check_settings()
c = e2e.calculator
OLD = {n: getattr(c, n) for n in ("run_compare", "_parse_compare_value", "COMPARE_TOOL", "TOOLS")}
spec = importlib.util.spec_from_file_location("calculator_fixed", FIX); fixed = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixed)
NEW = {n: getattr(fixed, n) for n in OLD}
c.CANNOT_COMPARE_SCALE = fixed.CANNOT_COMPARE_SCALE
EN = "Rank the three acquisitions described in Pfizer's FY2021 10-K by the consideration paid, from largest to smallest."
VI = "Xếp hạng ba thương vụ mua lại được mô tả trong báo cáo 10-K FY2021 của Pfizer theo giá mua, từ lớn nhất đến nhỏ nhất."
base = next(r for r in e2e.load_fb150() if r["financebench_id"] == "financebench_id_02416")
for arm, tools, q, n in (("fixed", NEW, EN, 3), ("fixed_vi", NEW, VI, 1), ("old", OLD, EN, 2)):
    for k, v in tools.items():
        setattr(c, k, v)
    for i in range(1, n + 1):
        out = E2E / "results" / "compare_rank_trial" / f"{arm}_{i}"; out.mkdir(parents=True, exist_ok=True)
        s = e2e.run("production_single_doc_nothink", [dict(base, question=q)], "live", out, 0.005)
        print(arm, i, s["cost_usd_new"], flush=True)
