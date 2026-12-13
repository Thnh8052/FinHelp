from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
MD = Path(r"C:/Users/ThanhDz/Downloads/DATN_Finance/FinAnalyst-AI_production/.claude/worktrees/eval-baselines/versions/02_multi_doc")
sys.path.insert(0, str(MD))
from _tmp_multi_tok import run_multidoc_cli
run_multidoc_cli(version_dir=HERE, version_id="v0_shared_no_planner", variant="v0_shared_no_planner", chunk_method="st1024")
