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


def test_the_think_run_of_04_12_reads_its_own_folders_and_run_names():
    """The last full run with thinking on (04/12, before tool mode): its own answer folders and retrieval run; only the four questions
    whose notes PR #37 changed may rebuild to another request (their excerpts are the same)."""
    p = run.paths("think_0412")
    assert p["results"]("single") == run.E2E / "production_single_doc" / "results"
    assert p["results"]("multi") == run.E2E / "production_multi_doc" / "results"
    assert p["run_name"]("single") == "production_single_doc" and p["run_name"]("multi") == run.e2e.MULTI
    assert p["answer_mode"] == "think" and p["out"] == run.HERE / "faithfulness_luna_think_0412.jsonl"
    assert p["note_only_changes"] == {"mdg_b12_008", "mdg_b15_012", "mdg_b20_001", "mdg_b20_005"}
    assert run.paths("tag")["run_name"]("single") == "production_single_doc_nothink" and run.paths("tag")["answer_mode"] == "tool"
