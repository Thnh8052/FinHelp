"""Multi-Doc v2: Planner Q13af + R5 + Hybrid 0.7/0.3 + Qwen top-15 + rel50 (8k stored)."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from _multi_common import run_multidoc_cli

if __name__ == "__main__":
    run_multidoc_cli(
        version_dir=HERE,
        version_id="v2_planner_q13af_rel50",
        variant="v2_planner_q13af_rel50",
        chunk_method="st1024",
    )
