"""Multi-Doc v4: Final Production (Chandra st1024_chandra parsed at 9bab31e + TK-49 + winrank K=10 + general R5)."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from _multi_common import run_multidoc_cli

if __name__ == "__main__":
    run_multidoc_cli(
        version_dir=HERE,
        version_id="v4_winrank10_chandra",
        variant="v4_winrank10_chandra",
        chunk_method="st1024_chandra",
    )
