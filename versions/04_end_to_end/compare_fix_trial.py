"""One live answer of FinanceBench 02416 with the scale-aware compare of fix/compare-units swapped into this process."""
import importlib.util, json, sys
from pathlib import Path
E2E = Path(sys.argv[1]).resolve(); FIX = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(E2E))
import run_e2e as R
e2e = R.e2e; R.check_settings()
spec = importlib.util.spec_from_file_location("calculator_fixed", FIX); fixed = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixed)
c = e2e.calculator
for name in ("run_compare", "_parse_compare_value", "COMPARE_TOOL", "TOOLS", "CANNOT_COMPARE_SCALE"):
    setattr(c, name, getattr(fixed, name))
assert c.TOOLS[1]["function"]["parameters"]["properties"]["items"]["items"]["properties"].get("scale")
rows = [r for r in e2e.load_fb150() if r["financebench_id"] == "financebench_id_02416"]
out = E2E / "results" / "single_compare_fix"; out.mkdir(parents=True, exist_ok=True)
print(json.dumps(e2e.run("production_single_doc_nothink", rows, "live", out, 0.01)))
