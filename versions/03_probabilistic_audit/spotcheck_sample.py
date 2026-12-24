"""Phase 5: Stratified random 30-question spot-check report (15 FB150 + 15 Gold v2 test).

Draws a deterministic stratified sample (seed=20261130), joins with the final retrieval results
(v3_chandra_final R3f & v4_winrank10_chandra), LLM sub-queries/plans, gold evidence snippets,
and baseline pass/fail comparison (BL1 & v0a), then renders:
  - results/spotcheck_demo.html (self-contained interactive demo report, zero external CDN)
  - results/spotcheck_demo.md   (clean thesis-ready summary table)
Runs 100% locally (0 GPU, 0 API).
"""
from __future__ import annotations

import html
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
VERSIONS_DIR = HERE.parent
if str(VERSIONS_DIR) not in sys.path:
    sys.path.insert(0, str(VERSIONS_DIR))

from _shared.datasets import SNAPSHOTS_DIR, load_audit_chunks, load_fb150, load_gold_v2, nd

SINGLE = VERSIONS_DIR / "01_single_doc"
MULTI = VERSIONS_DIR / "02_multi_doc"
OUT_DIR = HERE / "results"
SPOTCHECK_SEED = 20261130


def _load_map(path: Path) -> Dict[str, Dict[str, Any]]:
    if not path.exists():
        return {}
    return {r["id"]: r for r in (json.loads(l) for l in open(path, encoding="utf-8") if l.strip())}


def draw_fb150_sample(fb_rows: List[Dict[str, Any]], n: int = 15, seed: int = SPOTCHECK_SEED) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    by_type: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in fb_rows:
        by_type[r.get("question_type") or "other"].append(r)
    out: List[Dict[str, Any]] = []
    types = sorted(by_type)
    per = n // len(types)
    for t in types:
        pool = sorted(by_type[t], key=lambda x: x["financebench_id"])
        rng.shuffle(pool)
        out.extend(pool[:per])
    return sorted(out, key=lambda x: x["financebench_id"])[:n]


def draw_gold_v2_test_sample(v2_rows: List[Dict[str, Any]], n: int = 15, seed: int = SPOTCHECK_SEED) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    scored_test = [
        r for r in v2_rows
        if r["provenance"]["split"] == "test" and any("evidence_page_num" in e for e in (r.get("evidence") or []))
    ]
    by_st: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in scored_test:
        by_st[r.get("structure") or "other"].append(r)
    chosen: List[Dict[str, Any]] = []
    rem: List[Dict[str, Any]] = []
    total = len(scored_test)
    for st in sorted(by_st):
        pool = sorted(by_st[st], key=lambda x: x["financebench_id"])
        rng.shuffle(pool)
        take = min(len(pool), max(1, round(n * len(pool) / total)))
        chosen.extend(pool[:take])
        rem.extend(pool[take:])
    rng.shuffle(rem)
    if len(chosen) > n:
        rng.shuffle(chosen)
        chosen = chosen[:n]
    elif len(chosen) < n:
        chosen.extend(rem[: n - len(chosen)])
    return sorted(chosen, key=lambda x: x["financebench_id"])


def build_spotcheck_records() -> List[Dict[str, Any]]:
    fb_rows = load_fb150()
    v2_rows = load_gold_v2()
    ch_fb = {c["chunk_id"]: c for c in load_audit_chunks("st1024_chandra", "eval_84")}
    ch_v2 = {c["chunk_id"]: c for c in load_audit_chunks("st1024_chandra", "heldout_50")}

    v3_map = _load_map(SINGLE / "v3_chandra_final/results/per_question_R3f.jsonl")
    bl1_map = _load_map(SINGLE / "v0_paper_baselines/results/per_question_BL1_fb_lc1024.jsonl")
    v4_map = _load_map(MULTI / "v4_winrank10_chandra/results/per_question.jsonl")
    v0a_map = _load_map(MULTI / "v0_shared_no_planner/old/results/per_question_v0a_dense.jsonl")

    subq_path = SNAPSHOTS_DIR / "fb150_subqueries.json"
    subq_items = json.loads(subq_path.read_text(encoding="utf-8"))["items"] if subq_path.exists() else {}
    plan_path = SNAPSHOTS_DIR / "gold_v2_plans.json"
    plan_items = json.loads(plan_path.read_text(encoding="utf-8"))["plans"] if plan_path.exists() else {}

    records: List[Dict[str, Any]] = []
    for q in draw_fb150_sample(fb_rows, 15):
        qid = q["financebench_id"]
        res = v3_map.get(qid, {})
        base = bl1_map.get(qid, {})
        evs = [{"doc": q["doc_name"], "page": int(e["evidence_page_num"]) + 1, "text": (e.get("evidence_text") or "")[:360]}
               for e in (q.get("evidence") or []) if "evidence_page_num" in e]
        top_cids = res.get("top_chunk_ids") or []
        chunks_view = [
            {
                "chunk_id": cid,
                "doc": ch_fb[cid]["doc_id"],
                "pages": ch_fb[cid]["source_pages"],
                "preview": ch_fb[cid]["text"][:450],
            }
            for cid in top_cids
            if cid in ch_fb
        ]
        records.append({
            "track": "single_doc",
            "id": qid,
            "category": q.get("question_type") or "",
            "question": q["question"],
            "doc_scope": [q["doc_name"]],
            "llm_queries": (subq_items.get(qid) or {}).get("queries") or [],
            "gold_evidence": evs,
            "baseline_pass": bool(base.get("compl6", False)) if base else None,
            "final_pass": bool(res.get("compl6", False)) if res else None,
            "strict_hit": bool(res.get("strict_R6", False)) if res else None,
            "ctx_pass": bool(res.get("ctx_union_50", False)) if res else None,
            "n_chunks": len(top_cids),
            "retrieved": chunks_view,
        })

    for q in draw_gold_v2_test_sample(v2_rows, 15):
        qid = q["financebench_id"]
        res = v4_map.get(qid, {})
        base = v0a_map.get(qid, {})
        evs = [{"doc": nd(e["doc_name"]), "page": int(e["evidence_page_num"]) + 1, "text": (e.get("evidence_text") or "")[:360]}
               for e in (q.get("evidence") or []) if "evidence_page_num" in e]
        cids = res.get("chunks") or []
        chunks_view = [
            {
                "chunk_id": cid,
                "doc": nd(ch_v2[cid]["doc_id"]),
                "pages": ch_v2[cid]["source_pages"],
                "preview": ch_v2[cid]["text"][:450],
            }
            for cid in cids[:12]
            if cid in ch_v2
        ]
        plan_lines = [f"{p['query']} → {', '.join(nd(d) for d in p['docs'])}" for p in ((plan_items.get(qid) or {}).get("plan") or [])]
        records.append({
            "track": "multi_doc",
            "id": qid,
            "category": q.get("structure") or "",
            "question": q["question"],
            "doc_scope": [nd(d) for d in q["workspace"]],
            "llm_queries": plan_lines,
            "gold_evidence": evs,
            "baseline_pass": bool(base["page"]["comp"]) if ("page" in base) else None,
            "final_pass": bool(res["page"]["comp"]) if ("page" in res) else None,
            "strict_hit": bool(res["strict"]["comp"]) if ("strict" in res) else None,
            "ctx_pass": bool(res["context_cov"]["slot_anypage_compl"]) if ("context_cov" in res) else None,
            "n_chunks": len(cids),
            "retrieved": chunks_view,
        })
    return records


def render_md(records: List[Dict[str, Any]]) -> str:
    s_recs = [r for r in records if r["track"] == "single_doc"]
    m_recs = [r for r in records if r["track"] == "multi_doc"]
    s_ok = sum(1 for r in s_recs if r["final_pass"])
    m_ok = sum(1 for r in m_recs if r["final_pass"])
    lines = [
        "# Báo Cáo Spot-Check Ngẫu Nhiên 30 Câu Hỏi (Demo Kiểm Tra Xác Suất)",
        "",
        f"- **Seed lấy mẫu phân tầng cố định:** `{SPOTCHECK_SEED}` (15 câu FB150 + 15 câu tập `test` Gold v2).",
        f"- **Tỷ lệ đạt mẫu rút kiểm tra:** Single-Doc `v3/R3f` (`compl@6`): **{s_ok}/15** | Multi-Doc `v4` (`page_compl`): **{m_ok}/15**.",
        "",
        "| # | Nhánh | ID | Phân loại | Baseline (`v0`) | Final (`v3`/`v4`) | Context Cov | Gold Pages | Câu hỏi |",
        "| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |",
    ]
    b = lambda v: "PASS" if v is True else ("FAIL" if v is False else "—")
    for idx, r in enumerate(records, 1):
        # company + fiscal year of the filing (two filings of one company differ by year), each page once
        gp = ", ".join(dict.fromkeys(f"{'_'.join(e['doc'].split('_')[:2])}:p{e['page']}" for e in r["gold_evidence"]))
        qshort = r["question"].replace("|", "\\|")
        if len(qshort) > 105:
            qshort = qshort[:102] + "..."
        lines.append(
            f"| {idx} | `{r['track']}` | `{r['id']}` | `{r['category']}` | {b(r['baseline_pass'])} | "
            f"**{b(r['final_pass'])}** | {b(r['ctx_pass'])} | `{gp}` | {qshort} |"
        )
    return "\n".join(lines) + "\n"


def render_html(records: List[Dict[str, Any]]) -> str:
    e = html.escape
    cards = []
    for idx, r in enumerate(records, 1):
        cls_pass = "pass" if r["final_pass"] else "fail"
        b_badge = "PASS" if r["baseline_pass"] else ("FAIL" if r["baseline_pass"] is False else "N/A")
        f_badge = "PASS" if r["final_pass"] else ("FAIL" if r["final_pass"] is False else "N/A")
        ev_html = "".join(
            f"<li><b>{e(ev['doc'])} — p.{ev['page']}</b>: <code>{e(ev['text'])}</code></li>" for ev in r["gold_evidence"]
        )
        q_html = "".join(f"<li><code>{e(x)}</code></li>" for x in r["llm_queries"]) or "<li><i>(none)</i></li>"
        ch_html = "".join(
            f"<div class='chunk'><b>{e(c['doc'])} p.{e(str(c['pages']))}</b> ({e(c['chunk_id'])})<pre>{e(c['preview'])}</pre></div>"
            for c in r["retrieved"]
        )
        cards.append(f"""
        <div class="card {cls_pass}" data-track="{e(r['track'])}" data-pass="{cls_pass}">
          <div class="hdr">
            <span class="tag">{idx:02d} · {e(r['track'])} · {e(r['category'])}</span>
            <span class="id">{e(r['id'])}</span>
            <span class="badge b-{b_badge.lower()}">v0: {b_badge}</span>
            <span class="badge b-{f_badge.lower()}">Final: {f_badge}</span>
          </div>
          <p class="q">{e(r['question'])}</p>
          <details><summary>Sub-queries / Plan ({len(r['llm_queries'])}) & Gold Evidence ({len(r['gold_evidence'])})</summary>
            <h4>LLM Queries / Plan</h4><ul>{q_html}</ul>
            <h4>Gold Evidence</h4><ul>{ev_html}</ul>
          </details>
          <details><summary>Retrieved Chunks ({r['n_chunks']} total, showing up to {len(r['retrieved'])})</summary>{ch_html}</details>
        </div>""")

    s_ok = sum(1 for r in records if r["track"] == "single_doc" and r["final_pass"])
    m_ok = sum(1 for r in records if r["track"] == "multi_doc" and r["final_pass"])
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><title>FinAnalyst-AI Retrieval Spot-Check (30 Random Questions)</title>
<style>
  body{{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:1120px;margin:24px auto;padding:0 16px;background:#f8fafc;color:#0f172a}}
  h1{{margin:0 0 8px}} .meta{{color:#475569;margin-bottom:16px}}
  .bar button{{margin-right:8px;padding:6px 12px;border:1px solid #cbd5e1;border-radius:6px;background:#fff;cursor:pointer}}
  .bar button.active{{background:#0f172a;color:#fff;border-color:#0f172a}}
  .card{{background:#fff;border:1px solid #e2e8f0;border-left:5px solid #94a3b8;border-radius:8px;padding:12px 16px;margin:12px 0}}
  .card.pass{{border-left-color:#16a34a}} .card.fail{{border-left-color:#dc2626}}
  .hdr{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px}}
  .tag{{background:#e2e8f0;padding:2px 8px;border-radius:4px;font-weight:600}} .id{{font-family:monospace;color:#475569}}
  .badge{{padding:2px 8px;border-radius:4px;font-weight:700;font-size:12px}}
  .b-pass{{background:#dcfce7;color:#166534}} .b-fail{{background:#fee2e2;color:#991b1b}} .b-n\\/a{{background:#f1f5f9;color:#475569}}
  .q{{font-weight:600;margin:8px 0}} details{{margin-top:6px;font-size:13px}} summary{{cursor:pointer;color:#1d4ed8}}
  .chunk{{background:#f8fafc;border:1px solid #e2e8f0;padding:8px;margin:6px 0;border-radius:6px}}
  pre{{white-space:pre-wrap;margin:4px 0 0;font-size:12px;color:#334155}}
</style></head><body>
<h1>FinAnalyst-AI — Kiểm Tra Xác Suất Ngẫu Nhiên 30 Câu Hỏi (Seed {SPOTCHECK_SEED})</h1>
<div class="meta">Single-Doc <code>v3_chandra_final</code> (R3f compl@6): <b>{s_ok}/15</b> · Multi-Doc <code>v4_winrank10_chandra</code> (page_compl): <b>{m_ok}/15</b></div>
<div class="bar">
  <button class="active" onclick="filt('all',this)">Tất cả (30)</button>
  <button onclick="filt('single_doc',this)">Single-Doc (15)</button>
  <button onclick="filt('multi_doc',this)">Multi-Doc Test (15)</button>
  <button onclick="filt('fail',this)">Chỉ câu FAIL</button>
</div>
{''.join(cards)}
<script>
function filt(kind,btn){{
  document.querySelectorAll('.bar button').forEach(b=>b.classList.remove('active'));btn.classList.add('active');
  document.querySelectorAll('.card').forEach(c=>{{
    c.style.display=(kind==='all'||(kind==='fail'&&c.dataset.pass==='fail')||c.dataset.track===kind)?'block':'none';
  }});
}}
</script></body></html>"""


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    records = build_spotcheck_records()
    (OUT_DIR / "spotcheck_sample.json").write_text(json.dumps({"seed": SPOTCHECK_SEED, "records": records}, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "spotcheck_demo.md").write_text(render_md(records), encoding="utf-8")
    (OUT_DIR / "spotcheck_demo.html").write_text(render_html(records), encoding="utf-8")
    print(f"[SAVED] {OUT_DIR / 'spotcheck_demo.html'} & spotcheck_demo.md ({len(records)} questions)", flush=True)


if __name__ == "__main__":
    main()
