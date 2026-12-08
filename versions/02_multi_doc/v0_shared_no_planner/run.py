"""Multi-Doc v0: Shared-Pool No-Planner Baselines (v0a Dense, v0b Dense + Qwen3)."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from _multi_common import run_multidoc_cli

if __name__ == "__main__":
    run_multidoc_cli(
        version_dir=HERE,
        version_id="v0_shared_no_planner",
        variant="v0_shared_no_planner",
        chunk_method="st1024",
    )
