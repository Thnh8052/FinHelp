# Step A: versions/ made self-contained (2026-12-02)

`versions/` is not tracked by git, so every change is recorded here. Originals of the five edited files are in `_restructure/orig/` (same relative paths).
Only the input root changed: `versions/_data/` has the same relative layout as the former `experiments/` root.

## New things

| Path | What |
|---|---|
| `versions/_data/` | 32,401 files, 1,566.4 MB, built with `os.link` (NTFS hardlinks, 0 bytes copied). `MANIFEST.csv` lists relative path, size, source, link count. |
| `versions/_data/scripts/retrieval_audit/eval_routing_suite.py` | The only REAL copy (8.7 KB). It hard-codes `ROOT`/`EXP`, so it could not be a hardlink (editing a hardlink would edit the original). 2 lines changed, see below. |
| `versions/_restructure/build_data.py` | Rebuilds `_data/` (idempotent: re-running skips files that are already linked). |
| `versions/_restructure/hash_results.py` | sha256 of every `results/` file, used to compare before/after. |

Hardlinked per source subfolder (relative to `experiments/` and to `versions/_data/`):

| Subfolder | Files | MB | Read by |
|---|---:|---:|---|
| data/pdfs/eval_84 | 84 | 165.5 | `EVAL_84_PDFS` |
| data/pdfs/heldout_50 | 51 | 80.2 | `HELDOUT_50_PDFS` |
| data/gold_v1/financebench_150/financebench_open_source.jsonl | 1 | 0.9 | `FB150_GOLD` |
| data/gold_review/multidoc_gold_200_v2_company_split.jsonl | 1 | 1.1 | `V2_GOLD` |
| data/gold_review/split_manifest.json | 1 | 0.0 | `V2_SPLIT_MANIFEST` |
| outputs/cache/multi_doc_planner/catalog_vlm3.jsonl | 1 | 0.0 | `V2_CATALOG`, G3 ablation |
| outputs/cache/multi_doc_planner/catalog_heldout50.jsonl | 1 | 0.0 | G3 ablation (`g3_compare`, `g3_debug`, `eval_routing_suite`) |
| outputs/parsing/1_docling_raw/eval_84 | 12,265 | 812.9 | `DOCLING_RAW_84` |
| outputs/parsing_report/audit_b5_2026-11-25/pp/eval_84 | 12,181 | 111.2 | `DOCLING_PP_84` |
| outputs/parsing_report/audit_b5_2026-11-25/pp/heldout_50 | 7,789 | 67.7 | `DOCLING_PP_50` |
| outputs/chunking_audit/st1024 | 2 | 97.0 | `CHUNKS_AUDIT_DIR` |
| outputs/chunking_audit/st1024_chandra | 3 | 96.9 | `CHUNKS_AUDIT_DIR` |
| outputs/embedding/audit_2026-11-25/st1024 | 6 | 54.5 | `EMB_AUDIT_DIR` |
| outputs/embedding/audit_2026-11-25/st1024_chandra | 4 | 54.6 | `EMB_AUDIT_DIR` |
| outputs/retrieval_audit/cache/fb150_qwen_scores.jsonl | 1 | 4.8 | seed cache, single doc v2/v3 |
| outputs/retrieval_audit/cache/gold_v2_query_vectors.pkl | 1 | 4.7 | seed cache, multi doc |
| outputs/retrieval_audit/cache/gold_v2_qwen_scores.jsonl | 1 | 14.0 | seed cache, multi doc |
| outputs/gold_v2/plans_wrong_{k3_u0,k3_u1,k3_u2,k3_u3,k4,k5}.json | 6 | 0.4 | robustness block of every multi doc version (silently skipped if missing, so a missing file shows up as metric drift) |
| outputs/gold_v2/plans_v2gold.json | 1 | 0.1 | G3 ablation (`doc_routing_strategies`) |

Not copied because nothing in `versions/` reads them: `data/routing_audit/`, `data/ambiguity/` (only used by functions of `eval_routing_suite.py` that `versions/` never calls), other chunking/embedding methods (`fixed_*`, `page`, `parent_child`, `recursive_*`, `v3`).

## Code edits (file:line, before -> after)

1. `versions/_shared/datasets.py:17-19` (this one line repoints every dataset constant plus the 4 files that import `EXP_DIR`: `01_single_doc/v2_st1024_rerank_subq/run.py`, `01_single_doc/v3_chandra_final/run.py`, `02_multi_doc/_multi_common.py`, `verify_gpu_parity.py` via `EMB_AUDIT_DIR`)
   - before: `EXP_DIR = PROD_ROOT / "experiments"`
   - after: two comment lines (origin + date) and `EXP_DIR = VERSIONS_DIR / "_data"`

2. `versions/02_multi_doc/ablations/g3_forcing_vs_suggest/doc_routing_strategies.py`
   - line 28-29 before: `ROOT = Path(__file__).resolve().parents[3]` and `sys.path.insert(0, str(ROOT / "experiments" / "scripts" / "retrieval_audit"))`
     (note: `parents[3]` from this folder is `versions/`, not the production root, so the old line was already wrong here)
   - line 28-31 after: `VERSIONS = Path(__file__).resolve().parents[3]`, `sys.path.insert(0, str(VERSIONS))`, `from _shared.datasets import EXP_DIR`, `sys.path.insert(0, str(EXP_DIR / "scripts" / "retrieval_audit"))`
   - line 35 -> 37 before: `EXP = ROOT / "experiments"`; after: `EXP = EXP_DIR`
   - line 89 -> 91 before: `snap = ROOT / "versions" / "_shared" / "snapshots"`; after: `snap = VERSIONS / "_shared" / "snapshots"`
   - line 103 -> 105 before: `out = EXP / "outputs" / "gold_v2" / "doc_routing_strategies.json"`; after: `out = Path(__file__).with_name("doc_routing_strategies.json")` (the result goes next to the script, where the previous copy already lived; `_data` stays read-only inputs)
   - Run once after the edit (0 GPU, 0 API): the output file is byte-identical to the previous one.

3. `versions/02_multi_doc/ablations/g3_forcing_vs_suggest/g3_compare.py:9` and `g3_debug.py:9`
   - before: `EXP = Path(r"C:\Users\ThanhDz\Downloads\DATN_Finance\FinAnalyst-AI_production\experiments")`
   - after: `EXP = Path(__file__).resolve().parents[3] / "_data"`
   - Not run: both need `argv[1]` = a backend checkout of another commit (git worktree).

4. `versions/02_multi_doc/ablations/company_matching_new_vs_old/v4_attribution.py:9`
   - before: `ROOT = Path(r"C:\Users\ThanhDz\Downloads\DATN_Finance\FinAnalyst-AI_production")`
   - after: `ROOT = Path(__file__).resolve().parents[4]`
   - Not run: needs a live GPU (`argv[1]` = REMOTE_GPU_URL). It reads inputs through `_multi_common` -> `EXP_DIR`, so it now reads `_data` too.

5. `versions/_data/scripts/retrieval_audit/eval_routing_suite.py` (real copy of `experiments/scripts/retrieval_audit/eval_routing_suite.py`, no sibling module is imported by it)
   - line 19 before: `ROOT = Path(__file__).resolve().parents[3]`; after: `ROOT = Path(__file__).resolve().parents[4]` (production root, so `ROOT / "backend"` still resolves)
   - line 26 before: `EXP = ROOT / "experiments"`; after: `EXP = ROOT / "versions" / "_data"`

## Mentions left as they are (text only, no runtime read)

- `versions/01_single_doc/v2_st1024_rerank_subq/run.py:25` (argparse help text)
- `versions/02_multi_doc/_multi_common.py:611` (comment) and `:778` (argparse help text)
- `versions/02_multi_doc/ablations/g3_forcing_vs_suggest/doc_routing_strategies.py:21` (docstring usage line) and the "was ..." comment on line 28
- `versions/_shared/metrics.py:5` and `:554` (docstrings)
- `versions/build_reports.py:210` (text written into the generated report)
- `versions/02_multi_doc/README.md:34` (text)
- `versions/01_single_doc/v1_docling_sliding/config.json:4` (descriptive `"parser"` string; the file is read, but this value never reaches `metrics.json`)
- `versions/00_dataset_profile/dataset_manifest.json` (8 recorded absolute paths, regenerated only by `profile_datasets.py`, which now writes `_data` paths)
- every `results/run.log` and `results/run_manifest.json` under `01_single_doc`, `02_multi_doc` (outputs of earlier runs; regenerated by each replay, so they now show `_data` paths)
- `versions/_restructure/orig/*` (the saved originals)

## Things outside versions/ that still read experiments/ (not edited)

- `frontend/scripts/test-highlight.mjs:111` `experiments/data/pdfs/eval_84` -> available as `versions/_data/data/pdfs/eval_84`; `:112` `experiments/outputs/parsing/4_postprocessed/eval_84` is NOT in `_data` (the test prints SKIP and passes when either folder is missing).
- `.claude/launch.json` lines 30, 127, 235: dev servers for `experiments/outputs/parsing_report/owner_label`, `experiments/scripts/gold_review` (`serve_multidoc_review`), `experiments/outputs/parsing_report/review_remaining`. They need `experiments/` at its new place.

## Results (all measured on this machine, 2026-12-02)

- Disk: used KB 390,092,288 before building `_data/`, 390,102,128 right after (+9.6 MB of directory records for 32,400 links; the data is 1,566.4 MB).
- `run_all_verify.py` before the edits: `_restructure/verify_before.log`, 933 s, every runner 0.00 drift, `[ALL 9 VERSIONS + STABILITY + STEPS VERIFIED]`.
- `run_all_verify.py` after the edits (full run, restarted after a machine shutdown killed the first attempt; that partial log is `verify_after_interrupted.log`): `_restructure/verify_after.log`, 1137 s, every runner 0.00 drift, `[ALL 9 VERSIONS + STABILITY + STEPS VERIFIED]`. The two logs are identical once run times and timestamps are removed.
- Result files: sha256 of all 132 files under `versions/**/results/` (non-log) compared before and after: the only differences are the 36 `run_manifest.json` files (timestamp and input path fields). Every `metrics.json` and `per_question.jsonl` is byte-identical.
- Isolation proof: the whole after run (11 python processes) ran with a Python audit hook recording every `open`, `listdir`, `scandir`, `walk` and `glob` call on a path containing `experiments`: 0 events (`audit_after.tsv`); 1115 events on `versions/_data`.
- `_shared/test_shared.py`: PASSED before (`test_shared_before.log`) and after (`test_shared_after.log`), same output apart from times and temp paths.
- `doc_routing_strategies.py` (G3 ablation, 0 GPU, 0 API) run once after the edit: output file byte-identical to the previous one.
