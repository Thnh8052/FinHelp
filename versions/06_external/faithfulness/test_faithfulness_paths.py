"""A labelled run reads the labelled answer folders and writes beside the stored audit, never over it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402


def test_unlabelled_paths_are_the_stored_audit():
    p = run.paths("")
    assert p["results"]("single") == run.E2E / "results" / "single" and p["results"]("multi") == run.E2E / "results" / "multi"
    assert p["out"] == run.HERE / "faithfulness_luna.jsonl" and p["summary"] == run.HERE / "summary.json"
    assert p["readme"] == run.HERE / "README.md" and p["cache"] == run.HERE / "items_cache.jsonl"


def test_a_labelled_run_reads_the_tag_answers_and_writes_its_own_files():
    p = run.paths("tag")
    assert p["results"]("single") == run.E2E / "results" / "single_tag" and p["results"]("multi") == run.E2E / "results" / "multi_tag"
    assert p["out"] == run.HERE / "faithfulness_luna_tag.jsonl" and p["summary"] == run.HERE / "summary_tag.json"
    assert p["readme"] == run.HERE / "README_tag.md" and p["cache"] == run.HERE / "items_cache_tag.jsonl"
