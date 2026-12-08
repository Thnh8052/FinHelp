"""Judge the VT-12c tool-arm answers with the same judge, prompt and settings as the stored ON run (versions/04_end_to_end/judge.py);
only the three file paths point at results/multi_tool. Arguments are judge.py's (--dry, --all --cap X)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "04_end_to_end"))
import judge  # noqa: E402

import os  # noqa: E402
OUT = HERE / "results" / os.environ.get("VT12_JUDGE_DIR", "multi_tool")  # multi_nt for VT-12d
judge.ANSWERS, judge.JUDGED, judge.SUMMARY = OUT / "answers.jsonl", OUT / "judge_luna.jsonl", OUT / "judge_summary.md"

if __name__ == "__main__":
    judge.main()
