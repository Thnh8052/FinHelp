"""Multi-Doc v3: TK-49 Production Config on Docling st1024 (pre-Chandra, winrank K=15)."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from _multi_common import run_multidoc_cli

if __name__ == "__main__":
    run_multidoc_cli(
        version_dir=HERE,
        version_id="v3_tk49_prod",
        variant="v3_tk49_prod",
        chunk_method="st1024",
    )
