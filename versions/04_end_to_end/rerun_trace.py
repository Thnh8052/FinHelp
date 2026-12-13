"""Re-write the 20 answers the tag faithfulness audit flagged as contradicting the excerpts, with tool traces: results/<config>_tag_trace/."""
import json, shutil, sys
from pathlib import Path
E2E = Path(sys.argv[1]).resolve(); MODE = sys.argv[2]; CAP = float(sys.argv[3])
sys.path.insert(0, str(E2E))
import run_e2e as R
e2e = R.e2e
R.check_settings()
F = [json.loads(l) for l in open(E2E.parent / "06_external/faithfulness/faithfulness_luna_tag.jsonl", encoding="utf-8")]
ids = {}
for v in F:
    if v["has_contradiction"]:
        c, i = v["key"].split(":"); ids.setdefault(c, []).append(i)
for config, want in ids.items():
    run, load = R.CONFIGS[config]
    rows = [r for r in load() if r["financebench_id"] in set(want)]
    out = R.out_dir(config, 1, "tag_trace"); out.mkdir(parents=True, exist_ok=True)
    if config == "multi":  # same unlisted-company check as the tag answers: same requests
        shutil.copy(R.out_dir("multi", 1, "tag") / "unlisted.jsonl", out / "unlisted.jsonl")
    print(config, len(rows), json.dumps(e2e.run(run, rows, MODE, out, CAP / 2)))
