"""Multi-Doc v1: Planner Baseline (dense | item-fus8 | rr6, no BM25, no R5)."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from _multi_common import run_multidoc_cli

if __name__ == "__main__":
    run_multidoc_cli(
        version_dir=HERE,
        version_id="v1_planner_baseline",
        variant="v1_planner_baseline",
        chunk_method="st1024",
    )
