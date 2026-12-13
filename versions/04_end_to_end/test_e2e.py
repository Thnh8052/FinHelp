"""Tests for 04_end_to_end/e2e.py (written before the code, 04/12/2026). 0 API: the model call is replaced below the production client
(llm_client._complete), so production's generate_answer and chat_completion still run and record their token counts.
Run: backend/.venv/Scripts/python.exe -m pytest versions/04_end_to_end/test_e2e.py -q"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

E2E_DIR = Path(__file__).resolve().parent
VERSIONS_DIR = E2E_DIR.parent
for p in (str(VERSIONS_DIR), str(E2E_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from _shared.datasets import BACKEND_DIR, load_fb150  # noqa: E402

os.environ.setdefault("SECRET_KEY", "throwaway_key_for_tests_only_0412")  # production settings need one; no token is made here
_prev = os.getcwd()
os.chdir(BACKEND_DIR)  # production settings read backend/.env from the working directory
try:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    import e2e  # noqa: E402
    from app.modules.generation import generator, llm_client  # noqa: E402
    from app.modules.query_router.input_policy import decide  # noqa: E402
    from app.modules.query_router.target_scope import decide_targets  # noqa: E402
    from app.modules.generation.generator import SYSTEM_V5  # noqa: E402
finally:
    os.chdir(_prev)

GOLD = load_fb150()
BY_ID = {r["financebench_id"]: r for r in GOLD}
TWO_PAGES = next(r for r in GOLD if len({e["evidence_page_num"] for e in r["evidence"]}) >= 2)


class FakeModel:
    """Stands in for the HTTP call: records the API's usage the way production does, returns a fixed answer."""

    def __init__(self, text="Capex was $1,577 million [1].\n<answer_meta>{\"status\": \"answered\", \"short_answer\": \"$1,577 million\", \"citations\": [1]}</answer_meta>",
                 usage=None):
        self.text, self.calls = text, 0
        self.usage = usage or {"prompt_tokens": 3000, "completion_tokens": 800, "prompt_cache_hit_tokens": 1000, "prompt_cache_miss_tokens": 2000,
                               "completion_tokens_details": {"reasoning_tokens": 500}}

    async def __call__(self, messages, max_tokens, *args, **kwargs):
        self.calls += 1
        llm_client._record_usage(self.usage)
        return self.text


@pytest.fixture
def fake(monkeypatch):
    model = FakeModel()
    monkeypatch.setattr(llm_client, "_complete", model)
    return model


def test_evidence_pages_are_the_gold_pages_once_each():
    for run in ("evidence_pages_pymupdf", "evidence_pages_markdown"):
        chunks = e2e.context_chunks(run, TWO_PAGES)
        want = list(dict.fromkeys(int(e["evidence_page_num"]) + 1 for e in TWO_PAGES["evidence"]))
        assert [c["page"] for c in chunks] == want, run
        assert all(c["document_id"] == TWO_PAGES["doc_name"] for c in chunks)
    page = want[0]
    raw = e2e.context_chunks("evidence_pages_pymupdf", TWO_PAGES)[0]["content"]
    assert raw == (e2e.PYMUPDF_PAGES / TWO_PAGES["doc_name"] / "pages" / f"page_{page:03d}.md").read_text(encoding="utf-8")
    md = e2e.context_chunks("evidence_pages_markdown", TWO_PAGES)[0]["content"]
    assert md == "\n\n".join(c["text"] for c in e2e.markdown_page_chunks()[(TWO_PAGES["doc_name"], page)])


def test_every_question_has_text_for_every_evidence_page():
    for r in GOLD:
        for run in ("evidence_pages_pymupdf", "evidence_pages_markdown"):
            chunks = e2e.context_chunks(run, r)
            assert chunks and all(c["content"].strip() for c in chunks), (run, r["financebench_id"])


def test_retrieval_runs_send_the_six_chunks_found():
    """Each 2x2 cell sends the 6 chunks its search ranked first, in that order, with their stored text; the production cell = v3 R3f."""
    files = {"production_single_doc": (VERSIONS_DIR / "01_single_doc" / "v3_chandra_final" / "results" / "per_question_R3f.jsonl",
                                       VERSIONS_DIR / "_data" / "outputs" / "chunking_audit" / "st1024_chandra" / "chunks_eval_84.jsonl")}
    for name in ("pymupdf_sliding", "pymupdf_structure", "production_parser_sliding"):
        files[name] = (E2E_DIR / "work" / "retrieval" / name / "per_question_R3f.jsonl", E2E_DIR / "work" / "stores" / name / "chunks_eval_84.jsonl")
    r = TWO_PAGES
    for name, (ranked, store) in files.items():
        top = next(json.loads(l)["top_chunk_ids"][:6] for l in open(ranked, encoding="utf-8") if json.loads(l)["id"] == r["financebench_id"])
        texts = {}
        for line in open(store, encoding="utf-8"):
            c = json.loads(line)
            if c["chunk_id"] in top:
                texts[c["chunk_id"]] = c
        chunks = e2e.context_chunks(name, r)
        assert [c["chunk_id"] for c in chunks] == top, name
        assert [c["content"] for c in chunks] == [texts[t]["text"] for t in top], name
        for c in chunks:  # the excerpt header names the page holding most of the chunk's tokens
            per_page = texts[c["chunk_id"]]["tokens_per_page"]
            assert str(c["page"]) == max(per_page, key=lambda p: (per_page[p], -int(p))), name
        req = e2e.build_request(name, r)
        assert req["messages"][1]["content"].count("--- Excerpt [") == 6


def test_paper_baseline_sends_the_six_chunks_of_the_financebench_paper_retrieval():
    """The retrieval baseline of chapter 5 (FinanceBench paper: PyMuPDF text, 1,024-character chunks, bge-base): its stored top 6, in order.
    Its store names the document doc_id and the page counts page_tok."""
    v0 = VERSIONS_DIR / "01_single_doc" / "v0_paper_baselines"
    r = TWO_PAGES
    top = next(json.loads(l)["top_chunk_ids"][:6] for l in open(v0 / "results" / "per_question_BL1_fb_lc1024.jsonl", encoding="utf-8")
               if json.loads(l)["id"] == r["financebench_id"])
    store = {}
    for line in open(v0 / "work" / "chunks_BL1_fb_lc1024.jsonl", encoding="utf-8"):
        c = json.loads(line)
        if c["chunk_id"] in top:
            store[c["chunk_id"]] = c
    chunks = e2e.context_chunks("paper_baseline", r)
    assert [c["chunk_id"] for c in chunks] == top
    assert [c["content"] for c in chunks] == [store[t]["text"] for t in top]
    assert [c["document_id"] for c in chunks] == [store[t]["doc_id"] for t in top]
    for c in chunks:
        per_page = store[c["chunk_id"]]["page_tok"]
        assert str(c["page"]) == max(per_page, key=lambda p: (per_page[p], -int(p)))


def test_no_documents_sends_no_excerpt():
    req = e2e.build_request("no_documents", GOLD[0])
    assert req["chunks"] == []
    assert "--- Excerpt" not in req["messages"][1]["content"] and GOLD[0]["question"] in req["messages"][1]["content"]


def test_own_knowledge_asks_without_excerpts_with_its_own_prompt(tmp_path, fake):
    r = GOLD[0]
    req = e2e.build_request("own_knowledge", r)
    assert req["chunks"] == [] and req["notes"] == []
    assert req["messages"] == [{"role": "system", "content": e2e.OWN_KNOWLEDGE_SYSTEM},
                               {"role": "user", "content": f"Report: {e2e.fb_label(r)}\nQuestion: {r['question']}"}]
    assert "own knowledge" in e2e.OWN_KNOWLEDGE_SYSTEM and "<answer_meta>" in e2e.OWN_KNOWLEDGE_SYSTEM
    e2e.run("own_knowledge", [r], mode="live", out_dir=tmp_path, max_usd=1.0)
    s = json.loads((tmp_path / "answers.jsonl").read_text(encoding="utf-8"))
    assert fake.calls == 1 and s["usage"]["completion_tokens"] == 800 and s["short_answer"] == "$1,577 million" and s["outcome"] == "not_checked"
    assert s["prompt"] == "own_knowledge"  # not the production prompt version


def test_messages_are_the_production_messages():
    r = TWO_PAGES
    req = e2e.build_request("evidence_pages_markdown", r)
    src, doc = e2e.fb_source(r), e2e.fb_scope_doc(r)
    notes = decide(r["question"], [src], 1).notes + decide_targets(r["question"], [doc], None, False, True).notes
    assert req["notes"] == notes
    assert req["messages"] == generator.build_messages(generator.build_context(req["chunks"]), r["question"], False, notes)
    assert req["messages"][0]["content"].startswith(SYSTEM_V5)
    assert req["chunks"][0]["document_label"] == e2e.fb_label(r)


def test_live_then_replay_reads_the_cache(tmp_path, fake):
    rows = GOLD[:2]
    out = e2e.run("evidence_pages_pymupdf", rows, mode="live", out_dir=tmp_path, max_usd=1.0)
    assert fake.calls == 2 and out["answered"] == 2
    saved = [json.loads(line) for line in (tmp_path / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [s["id"] for s in saved] == [r["financebench_id"] for r in rows]
    s = saved[0]
    assert s["usage"]["prompt_cache_hit_tokens"] == 1000 and s["usage"]["completion_tokens"] == 800 and s["usage"]["reasoning_tokens"] == 500
    assert s["cost_usd"] == pytest.approx(1000 * 0.006e-6 + 2000 * 0.30e-6 + 800 * 1.20e-6)
    assert s["short_answer"] == "$1,577 million" and s["status"] == "answered" and s["model"] == "deepseek-flash"
    again = e2e.run("evidence_pages_pymupdf", rows, mode="replay", out_dir=tmp_path)
    assert fake.calls == 2 and again["answered"] == 2 and again["cost_usd_new"] == 0


def test_replay_keeps_the_log_of_every_paid_run(tmp_path, fake):
    e2e.run("no_documents", GOLD[:1], mode="live", out_dir=tmp_path, max_usd=1.0)
    e2e.run("no_documents", GOLD[:2], mode="live", out_dir=tmp_path, max_usd=1.0)
    e2e.run("no_documents", GOLD[:2], mode="replay", out_dir=tmp_path)
    live_logs = sorted(tmp_path.glob("live_*.log"))
    assert len(live_logs) == 2 and all("financebench_id" in p.read_text(encoding="utf-8") for p in live_logs)
    assert len(list(tmp_path.glob("live_*_manifest.json"))) == 2 and (tmp_path / "replay.log").exists()


def test_live_skips_questions_already_answered(tmp_path, fake):
    e2e.run("no_documents", GOLD[:1], mode="live", out_dir=tmp_path, max_usd=1.0)
    e2e.run("no_documents", GOLD[:2], mode="live", out_dir=tmp_path, max_usd=1.0)
    assert fake.calls == 2


def test_replay_refuses_a_stale_answer(tmp_path, fake):
    e2e.run("evidence_pages_pymupdf", GOLD[:1], mode="live", out_dir=tmp_path, max_usd=1.0)
    path = tmp_path / "answers.jsonl"
    row = json.loads(path.read_text(encoding="utf-8"))
    row["request_sha"] = "0" * 64  # the prompt it was written for is no longer the prompt the code builds
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(e2e.StaleAnswer):
        e2e.run("evidence_pages_pymupdf", GOLD[:1], mode="replay", out_dir=tmp_path)


def test_live_stops_at_the_spending_cap(tmp_path, fake):
    out = e2e.run("evidence_pages_pymupdf", GOLD[:5], mode="live", out_dir=tmp_path, max_usd=0.002, concurrency=1)  # one call costs ~0.0016
    assert fake.calls == 2 and out["answered"] == 2 and out["not_run"] == 3


def test_live_needs_a_cap(tmp_path, fake):
    with pytest.raises(ValueError):
        e2e.run("no_documents", GOLD[:1], mode="live", out_dir=tmp_path, max_usd=None)


def test_dry_run_calls_nothing(tmp_path, fake):
    out = e2e.run("evidence_pages_markdown", GOLD[:3], mode="dry", out_dir=tmp_path)
    assert fake.calls == 0 and out["questions"] == 3 and out["estimated_usd"] > 0
    assert (tmp_path / "dry_run.md").exists() and not (tmp_path / "answers.jsonl").exists()


def test_production_output_checks_run_on_the_answer(tmp_path, monkeypatch):
    model = FakeModel(text="See ![chart](http://evil.example/x.png) the figure is 5 [1].\n<answer_meta>{\"status\": \"answered\", \"short_answer\": \"5\", \"citations\": [1]}</answer_meta>")
    monkeypatch.setattr(llm_client, "_complete", model)
    e2e.run("evidence_pages_pymupdf", GOLD[:1], mode="live", out_dir=tmp_path, max_usd=1.0)
    s = json.loads((tmp_path / "answers.jsonl").read_text(encoding="utf-8"))
    assert "evil.example" in s["answer_raw"] and "evil.example" not in s["answer_shown"]  # production policy.clean drops images
    assert s["outcome"] in ("accepted", "blocked") and isinstance(s["findings"], list)


def test_pilot_sample_is_fixed_and_shared_by_every_run():
    a, b = e2e.pilot_sample(GOLD, 10), e2e.pilot_sample(GOLD, 10)
    assert [r["financebench_id"] for r in a] == [r["financebench_id"] for r in b] and len(a) == 10
    assert [r["financebench_id"] for r in a] != [r["financebench_id"] for r in GOLD[:10]]


# ------------------------------------------------------------------ production_multi_doc (Gold v2, written before the code 04/12/2026)
from _shared.datasets import load_audit_chunks, load_gold_v2  # noqa: E402

_prev = os.getcwd()
os.chdir(BACKEND_DIR)
try:
    from app.modules.chat.scope import catalog_entry, document_label, readable_label, source_info  # noqa: E402
    from app.modules.generation.replies import EMPTY_PLAN_ANSWER  # noqa: E402
    from app.modules.query_router.planner import name_candidates  # noqa: E402
finally:
    os.chdir(_prev)

MULTI = "production_multi_doc"
GOLD_V2 = load_gold_v2()
V2 = {r["financebench_id"]: r for r in GOLD_V2}
V4 = {r["id"]: r for r in map(json.loads, open(VERSIONS_DIR / "02_multi_doc" / "v4_winrank10_chandra" / "results" / "per_question.jsonl", encoding="utf-8"))}


class MultiFake(FakeModel):
    """Answers the unlisted-company check (a JSON call) with `unlisted`, every other call with the fixed answer; counts each kind."""

    def __init__(self, unlisted=()):
        super().__init__()
        self.unlisted, self.checks, self.answers = list(unlisted), 0, 0

    async def __call__(self, messages, max_tokens, json_mode=False, *args, **kwargs):
        llm_client._record_usage(self.usage)
        if json_mode:
            self.checks += 1
            return json.dumps({"unlisted": self.unlisted})
        self.answers += 1
        return self.text


def test_multi_doc_sends_the_v4_chunks_in_order_with_production_labels():
    r = V2["mdg_b01_001"]
    req = e2e.build_request(MULTI, r, unlisted=[])
    assert [c["chunk_id"] for c in req["chunks"]] == V4[r["financebench_id"]]["chunks"]
    text = {c["chunk_id"]: c for c in load_audit_chunks("st1024_chandra", "heldout_50")}
    assert [c["content"] for c in req["chunks"]] == [text[c]["text"] for c in V4[r["financebench_id"]]["chunks"]]
    assert [c["page"] for c in req["chunks"]] == [text[c]["page_num"] for c in V4[r["financebench_id"]]["chunks"]]
    labels = {d.document_id: document_label(d) for d in e2e.v2_scope(r)}
    assert all(c["document_label"] == labels[c["document_id"]] for c in req["chunks"])
    assert req["chunks"][0]["document_label"].startswith("Costco Wholesale Corporation | 10-K | FY2015")
    assert req["messages"] == generator.build_messages(generator.build_context(req["chunks"]), r["question"], True, req["notes"])


def test_multi_doc_own_knowledge_names_every_selected_report_and_sends_no_excerpt():
    """Lower bound for Gold v2: the model answers from what it knows, told which reports the notebook holds; no input rule, no excerpt."""
    r = V2["mdg_b01_001"]
    req = e2e.build_request(e2e.MULTI_OWN, r)
    assert req["chunks"] == [] and req["messages"][0]["content"] == e2e.OWN_KNOWLEDGE_SYSTEM
    user = req["messages"][1]["content"]
    assert all(document_label(d) in user for d in e2e.v2_scope(r)) and user.endswith(f"Question: {r['question']}")


def test_multi_doc_oracle_sends_one_excerpt_per_primary_evidence_page_through_the_production_path():
    """Upper bound of retrieval for Gold v2: every primary evidence page once, as production's parser left it (its chunks joined),
    with the same input rules, notes and messages as the production run; a question with no evidence page gets no excerpt."""
    r = V2["mdg_b01_001"]
    pages = list(dict.fromkeys((e["doc_name"].lower(), int(e["evidence_page_num"]) + 1) for e in r["evidence"]
                               if "evidence_page_num" in e and e.get("is_primary", True)))
    req = e2e.build_request(e2e.MULTI_ORACLE, r, unlisted=[])
    assert [(c["document_id"], c["page"]) for c in req["chunks"]] == pages
    store = load_audit_chunks("st1024_chandra", "heldout_50")
    for c in req["chunks"]:
        assert c["content"] == "\n\n".join(x["text"] for x in store if x["doc_id"].lower() == c["document_id"] and x["page_num"] == c["page"])
    labels = {d.document_id: document_label(d) for d in e2e.v2_scope(r)}
    assert all(c["document_label"] == labels[c["document_id"]] for c in req["chunks"])
    assert req["messages"] == generator.build_messages(generator.build_context(req["chunks"]), r["question"], True, req["notes"])
    no_ev = next(x for x in V2.values() if not any("evidence_page_num" in e for e in x["evidence"] or []))
    assert e2e.oracle_chunk_pages(no_ev) == []


def test_multi_doc_scope_is_the_workspace_with_catalog_identity():
    r = V2["mdg_b01_001"]
    scope = e2e.v2_scope(r)
    assert len(scope) == len(r["workspace"]) and readable_label(scope[0]) == "Costco Wholesale Corporation 10-K FY2015"


def test_multi_doc_stopped_or_empty_plan_questions_get_the_fixed_reply_without_an_answer_call(tmp_path, monkeypatch):
    stopped, empty = V2["mdg_b18_011"], V2["mdg_b12_011"]
    scope = e2e.v2_scope(stopped)
    dec = decide(stopped["question"], [source_info(d) for d in scope], len(scope))
    a, b = e2e.build_request(MULTI, stopped, unlisted=[]), e2e.build_request(MULTI, empty, unlisted=[])
    assert (a["fixed_kind"], a["fixed"]) == ("period_unavailable", dec.message)
    assert (b["fixed_kind"], b["fixed"]) == ("empty_plan", EMPTY_PLAN_ANSWER["en"])
    model = MultiFake()
    monkeypatch.setattr(llm_client, "_complete", model)
    out = e2e.run(MULTI, [stopped, empty], mode="live", out_dir=tmp_path, max_usd=1.0)
    assert model.answers == 0 and out["fixed_replies"] == 2 and out["missing"] == 0
    recs = [json.loads(l) for l in (tmp_path / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["fixed_kind"] for r in recs] == ["period_unavailable", "empty_plan"] and all(r["cost_usd"] == 0 for r in recs)


def test_multi_doc_unlisted_company_with_a_compare_cue_gets_the_production_note():
    r = V2["mdg_b01_011"]  # "Compare Target's and Costco's net sales": Target is not selected
    req = e2e.build_request(MULTI, r, unlisted=["Target"])
    assert "fixed" not in req
    assert any(n.startswith("The question also asks about Target, which is NOT in the selected sources.") for n in req["notes"])


def test_multi_doc_unlisted_company_without_a_cue_is_refused_unsearched():
    r = V2["mdg_b02_012"]  # "What was the revenue for fiscal 2015": names no selected company, no compare cue
    req = e2e.build_request(MULTI, r, unlisted=["Acme"])
    assert req["fixed_kind"] == "out_of_scope" and "Acme" in req["fixed"]


def test_multi_doc_names_a_suggested_report_with_no_excerpt(monkeypatch):
    r = V2["mdg_b01_002"]  # names Costco: both Costco reports are suggested (G3 "resolved")
    kept = [c for c in V4[r["financebench_id"]]["chunks"] if not c.startswith("COSTCO_2019")]
    monkeypatch.setitem(e2e._v4_rows(), r["financebench_id"], {**V4[r["financebench_id"]], "chunks": kept})
    req = e2e.build_request(MULTI, r, unlisted=[])
    assert "No excerpt was found in: Costco Wholesale Corporation 10-K FY2019. Say that the figures of these sources could not be found in the documents; do not estimate them." in req["notes"]


def test_multi_doc_suggested_reports_were_all_searched_by_v4():
    """Production (G3 only suggests, d555b0c) adds a question search for a suggested report the plan skips; v4 has none, so it must never be needed."""
    for r in GOLD_V2:
        req = e2e.build_request(MULTI, r, unlisted=[])
        assert set(req.get("suggested", [])) <= set(V4[r["financebench_id"]]["docs_searched"]), r["financebench_id"]


def test_multi_doc_unlisted_check_runs_once_per_question_with_names_and_is_cached(tmp_path, monkeypatch):
    rows = [V2["mdg_b01_011"], V2["mdg_b01_002"]]
    with_names = [r for r in rows if name_candidates(r["question"], [catalog_entry(d) for d in e2e.v2_scope(r)])]
    assert [r["financebench_id"] for r in with_names] == ["mdg_b01_011"]
    model = MultiFake(unlisted=["Target"])
    monkeypatch.setattr(llm_client, "_complete", model)
    e2e.run(MULTI, rows, mode="live", out_dir=tmp_path, max_usd=1.0)
    assert model.checks == 1 and model.answers == 2
    checks = [json.loads(l) for l in (tmp_path / "unlisted.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(c["id"], c["unlisted"]) for c in checks] == [("mdg_b01_011", ["Target"])] and checks[0]["cost_usd"] > 0
    rec = {json.loads(l)["id"]: json.loads(l) for l in (tmp_path / "answers.jsonl").read_text(encoding="utf-8").splitlines()}
    assert any("Target" in n for n in rec["mdg_b01_011"]["notes"])
    e2e.run(MULTI, rows, mode="replay", out_dir=tmp_path)
    assert model.checks == 1  # replay reads the cached check


def test_multi_doc_replay_without_the_unlisted_check_refuses(tmp_path):
    with pytest.raises(RuntimeError, match="unlisted"):
        e2e.run(MULTI, [V2["mdg_b01_011"]], mode="replay", out_dir=tmp_path)


def test_each_answer_keeps_the_tool_calls_it_made(tmp_path, monkeypatch):
    """Tool mode: every call of `calculate` / `compare` (name, arguments the model sent, reply of the code) is kept with its own answer,
    in order, even when answers are written at the same time."""
    import asyncio
    from app.modules.generation import calculator

    async def writes_with_tools(question, chunks, notes, max_tokens):  # as calculator.answer: one dispatch_tool per tool call
        n = len(question)
        calculator.dispatch_tool("compare", f'{{"items": [{{"label": "A", "value": "{n}"}}, {{"label": "B", "value": "322"}}]}}')
        await asyncio.sleep(0.01)  # the other answer writes in between
        calculator.dispatch_tool("calculate", f'{{"expression": "{n} / 2"}}')
        return "A [1].\n<answer_meta>{\"status\": \"answered\", \"short_answer\": \"A\", \"citations\": [1]}</answer_meta>"

    monkeypatch.setattr(generator, "generate_answer", writes_with_tools)
    rows = [r for r in GOLD if len(r["question"]) != len(GOLD[0]["question"])][:1] + GOLD[:1]
    e2e.run("evidence_pages_pymupdf", rows, mode="live", out_dir=tmp_path, max_usd=1.0, concurrency=2)
    saved = [json.loads(l) for l in (tmp_path / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(saved) == 2
    for s in saved:
        n = len(s["question"])
        assert [c["name"] for c in s["tool_calls"]] == ["compare", "calculate"]
        assert s["tool_calls"][1] == {"name": "calculate", "arguments": f'{{"expression": "{n} / 2"}}', "result": {"value": n / 2 if n % 2 else n // 2}}
