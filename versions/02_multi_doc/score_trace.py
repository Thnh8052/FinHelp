"""Score trace of a multi-doc version: for every question, every searched document and every chunk the searches looked at, the first-stage
cosine, the Qwen3 score, its ratio to the best score of its search (what rel compares), whether the chunk holds a gold evidence page, and the
FIRST rule that dropped it, in production order (hybrid_search.allocate_planned):

  below_rerank_head   beyond the first MULTIDOC_RERANK_TOP_N chunks of its search (never scored by Qwen3)
  cut_rel             Qwen3 score < MULTIDOC_REL_THRESHOLD x the best Qwen3 score of its search
  cut_question_keep   the search with the question over all documents keeps only MULTIDOC_QUESTION_KEEP chunks
  cut_chunk_cap       round robin across searches reached the chunk ceiling before its turn
  cut_token_budget    its turn came after the token budget was spent
  chosen              sent to the answer model

A chunk seen by several searches keeps its best outcome. The decisions are recomputed from the captured lanes and checked against the chunks
production chose for every question (exact). Replay only: 0 GPU, 0 API.

  backend/.venv/Scripts/python.exe versions/02_multi_doc/score_trace.py                 # v4 (production)
  backend/.venv/Scripts/python.exe versions/02_multi_doc/score_trace.py --version v3_tk49_prod
Output: versions/02_multi_doc/score_trace/<version>/{score_trace.jsonl, summary.json, score_trace.html}
"""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

ORDER = ["chosen", "cut_token_budget", "cut_chunk_cap", "cut_question_keep", "cut_rel", "below_rerank_head"]
LABEL = {"chosen": "được chọn", "cut_token_budget": "hết ngân sách token", "cut_chunk_cap": "hết trần số đoạn (round robin)",
         "cut_question_keep": "làn câu hỏi chỉ giữ 3", "cut_rel": "dưới rel × điểm cao nhất", "below_rerank_head": "ngoài phần reranker xem"}
BUCKETS = [(0.9, "≥ 0,9"), (0.7, "0,7–0,9"), (0.5, "0,5–0,7"), (0.2, "0,2–0,5"), (0.0, "< 0,2"), (None, "chưa chấm")]
VERSIONS = {"v2_planner_q13af_rel50": "st1024", "v3_tk49_prod": "st1024", "v4_winrank10_chandra": "st1024_chandra"}


def _rr(rankings: Sequence[Sequence[str]], limit: int) -> List[str]:
    """fusion.round_robin_merge (same rule, copied so this module needs no backend import)."""
    merged, seen, depth = [], set(), 0
    longest = max((len(r) for r in rankings), default=0)
    while len(merged) < limit and depth < longest:
        for r in rankings:
            if depth < len(r) and r[depth] not in seen and len(merged) < limit:
                merged.append(r[depth])
                seen.add(r[depth])
        depth += 1
    return merged


def classify(lanes: Sequence[Tuple[List[str], Dict[str, float]]], tokens: Dict[str, int], *, max_chunks: int, max_tokens: int,
             rel: float, keep: int) -> Dict[str, Any]:
    """lanes = [(ranking after rerank, {chunk: Qwen3 score of the head})...], the last one being the question search (allocate_planned)."""
    kept = []
    for r, sc in lanes:  # hybrid_search._near_best
        k = [c for c in r if c in sc and sc[c] >= rel * max(sc.values())] if sc else list(r)
        kept.append(k or r[:1])
    kept_q = kept[-1][:keep]
    kept = kept[:-1] + [kept_q]
    rr = _rr(kept, max_chunks)
    chosen, used = [], 0
    for c in rr:
        if chosen and used + tokens.get(c, 0) > max_tokens:
            break
        chosen.append(c)
        used += tokens.get(c, 0)
    chosen_set, rr_set = set(chosen), set(rr)
    status: Dict[str, str] = {}
    out_lanes = []
    for i, (r, sc) in enumerate(lanes):
        best = max(sc.values()) if sc else None
        kept_i = set(kept[i])
        lane_rows = []
        for c in r:
            if c in chosen_set:
                s = "chosen"
            elif c in rr_set:
                s = "cut_token_budget"
            elif c in kept_i:
                s = "cut_chunk_cap"
            elif sc and c not in sc:
                s = "below_rerank_head"
            elif i == len(lanes) - 1 and sc and sc[c] >= rel * best:
                s = "cut_question_keep"
            else:
                s = "cut_rel"
            q = sc.get(c)
            lane_rows.append({"chunk": c, "qwen": q, "rel": round(q / best, 4) if q is not None and best else None, "status": s})
            if c not in status or ORDER.index(s) < ORDER.index(status[c]):
                status[c] = s
        out_lanes.append(lane_rows)
    return {"chosen": chosen, "status": status, "lanes": out_lanes}


def _bucket(x) -> str:
    if x is None:
        return "chưa chấm"
    return next(lbl for t, lbl in BUCKETS if t is not None and x >= t)


async def collect(version: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    from _multi_common import run_multidoc_version_async
    trace: Dict[str, Any] = {}
    res = await run_multidoc_version_async(version_dir=None, version_id=f"trace_{version}", variant=version, chunk_method=VERSIONS[version],
                                           mode="replay", trace=trace, log_path=HERE / "score_trace" / version / "run.log")
    return trace, res["per_question"]["per_question.jsonl"]


def build(version: str) -> Dict[str, Any]:
    from _shared.datasets import load_audit_chunks, load_gold_v2, nd
    from _shared.metrics import chunk_pages

    trace, rows = asyncio.run(collect(version))
    gold = {q["financebench_id"]: q for q in load_gold_v2()}
    chunks = {c["chunk_id"]: c for c in load_audit_chunks(VERSIONS[version], "heldout_50")}
    out_dir = HERE / "score_trace" / version
    out_dir.mkdir(parents=True, exist_ok=True)

    records, mismatch = [], []
    for r in rows:
        t = trace.get(r["id"])
        if not t:
            continue
        lanes = [(ln["post"], ln["qwen"]) for ln in t["lanes"]]
        a, st = t["alloc"], t["settings"]
        got = classify(lanes, a["tokens"], max_chunks=a["max_chunks"], max_tokens=a["max_tokens"], rel=st["rel"], keep=st["keep"])
        if got["chosen"] != a["chosen"] or got["chosen"] != t["chosen"]:
            mismatch.append(r["id"])
        ev: Dict[str, set] = defaultdict(set)  # gold evidence pages per document
        for it in (r.get("page") or {}).get("items", []):
            ev[it["doc"]].add(it["page"])
        dense: Dict[str, float] = {}
        for ln in t["lanes"]:
            for c, v in ln["dense"].items():
                if v is not None:
                    dense[c] = max(v, dense.get(c, -1.0))
        best_q: Dict[str, float] = {}
        rank: Dict[str, int] = {}
        for ln_rows in got["lanes"]:
            for i, x in enumerate(ln_rows):
                if x["qwen"] is not None:
                    best_q[x["chunk"]] = max(x["qwen"], best_q.get(x["chunk"], -1.0))
                rank[x["chunk"]] = min(i + 1, rank.get(x["chunk"], 10 ** 6))
        pre_rank: Dict[str, int] = {}  # best position in the first-stage order (dense + BM25) over the searches
        for ln in t["lanes"]:
            for i, c in enumerate(ln["pre"]):
                pre_rank[c] = min(i + 1, pre_rank.get(c, 10 ** 6))
        best_rel: Dict[str, float] = {}
        for ln_rows in got["lanes"]:
            for x in ln_rows:
                if x["rel"] is not None:
                    best_rel[x["chunk"]] = max(x["rel"], best_rel.get(x["chunk"], -1.0))
        docs = []
        for d in dict.fromkeys(list(r.get("docs_required") or []) + list(r.get("docs_searched") or [])):
            cs = [c for c in got["status"] if nd(chunks[c]["doc_id"]) == d] if got["status"] else []
            cs.sort(key=lambda c: (-(best_q.get(c) if best_q.get(c) is not None else -1), rank.get(c, 0)))
            docs.append({
                "doc": d, "required": d in (r.get("docs_required") or []), "searched": d in (r.get("docs_searched") or []),
                "evidence_pages": sorted(ev.get(d, ())),
                "chunks": [{"chunk": c, "pages": sorted(chunk_pages(chunks[c])), "evidence": bool(set(chunk_pages(chunks[c])) & ev.get(d, set())),
                            "first_stage_rank": pre_rank.get(c), "dense": round(dense[c], 4) if c in dense else None, "qwen": round(best_q[c], 4) if c in best_q else None,
                            "rel": best_rel.get(c), "tokens": a["tokens"].get(c), "status": got["status"][c]} for c in cs],
            })
        records.append({"id": r["id"], "split": r["split"], "structure": r["structure"], "question": gold[r["id"]]["question"],
                        "n_required": len(r.get("docs_required") or []), "page_pass": bool((r.get("page") or {}).get("comp")),
                        "scored": "page" in r, "max_chunks": a["max_chunks"], "max_tokens": a["max_tokens"],
                        "used_tokens": sum(a["tokens"].get(c, 0) for c in got["chosen"]), "n_chosen": len(got["chosen"]),
                        "n_searches": len(t["lanes"]), "settings": st, "docs": docs})
    if mismatch:
        raise SystemExit(f"recomputed decisions differ from production for {len(mismatch)} questions: {mismatch[:10]}")
    with open(out_dir / "score_trace.jsonl", "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    summary = summarize(records)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "score_trace.html").write_text(render(version, records, summary), encoding="utf-8")
    print(f"[score_trace] {version}: {len(records)} questions traced, decisions = production for all; {out_dir / 'score_trace.html'}")
    return summary


def summarize(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    scored = [r for r in records if r["scored"]]
    ev_status, ev_bucket_status, all_bucket_status = Counter(), defaultdict(Counter), defaultdict(Counter)
    rel_of_cut_ev = Counter()
    by_n: Dict[int, Dict[str, Any]] = {}
    for r in scored:
        g = by_n.setdefault(r["n_required"], {"questions": 0, "pass": 0, "docs": 0, "chunks_bucket": Counter(), "status": Counter(),
                                              "evidence_status": Counter(), "tokens_used": 0, "tokens_cap": 0})
        g["questions"] += 1
        g["pass"] += r["page_pass"]
        g["tokens_used"] += r["used_tokens"]
        g["tokens_cap"] += r["max_tokens"]
        for d in r["docs"]:
            if not d["required"]:
                continue
            g["docs"] += 1
            for c in d["chunks"]:
                b = _bucket(c["qwen"])
                g["chunks_bucket"][b] += 1
                g["status"][c["status"]] += 1
                all_bucket_status[b][c["status"]] += 1
                if c["evidence"]:
                    ev_status[c["status"]] += 1
                    ev_bucket_status[b][c["status"]] += 1
                    g["evidence_status"][c["status"]] += 1
                    if c["status"] == "cut_rel" and c["rel"] is not None:
                        rel_of_cut_ev[f"{int(c['rel'] * 10) / 10:.1f}"] += 1
    return {
        "questions_scored": len(scored), "evidence_chunks_by_status": dict(ev_status),
        "evidence_chunks_by_qwen_bucket": {b: dict(v) for b, v in ev_bucket_status.items()},
        "all_required_doc_chunks_by_qwen_bucket": {b: dict(v) for b, v in all_bucket_status.items()},
        "rel_ratio_of_evidence_cut_by_rel": dict(sorted(rel_of_cut_ev.items())),
        "by_required_docs": {str(k): {**{kk: (dict(vv) if isinstance(vv, Counter) else vv) for kk, vv in v.items()}} for k, v in sorted(by_n.items())},
    }


# ------------------------------------------------------------------------------------------------ HTML (local page, no external resources)
CSS = """
:root{--bg:#fff;--fg:#1d2433;--mute:#667085;--line:#e4e7ec;--card:#f8f9fb;--ok:#127a3e;--bad:#b42318;--warn:#b54708;--ev:#fff4d6}
@media (prefers-color-scheme:dark){:root{--bg:#14161b;--fg:#e6e8ec;--mute:#98a2b3;--line:#2b303b;--card:#1b1f27;--ok:#47cd89;--bad:#f97066;--warn:#fdb022;--ev:#3a2f12}}
body{background:var(--bg);color:var(--fg);font:14px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;padding:16px;max-width:1280px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}
.mute{color:var(--mute)}table{border-collapse:collapse;width:100%;margin:8px 0;font-variant-numeric:tabular-nums}
th,td{border:1px solid var(--line);padding:4px 6px;text-align:right;white-space:nowrap}th{background:var(--card);font-weight:600}
td:first-child,th:first-child{text-align:left}.wrap{overflow-x:auto}
.s-chosen{color:var(--ok);font-weight:600}.s-cut_rel,.s-below_rerank_head{color:var(--mute)}.s-cut_token_budget,.s-cut_chunk_cap,.s-cut_question_keep{color:var(--warn);font-weight:600}
tr.ev td{background:var(--ev)}details{border:1px solid var(--line);border-radius:6px;margin:6px 0;padding:4px 8px;background:var(--card)}
summary{cursor:pointer}.pass{color:var(--ok);font-weight:600}.fail{color:var(--bad);font-weight:600}
.bar{display:inline-block;height:10px;background:var(--warn);vertical-align:middle}
input{padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);width:min(420px,100%)}
"""


def _t(rows: List[List[Any]], head: List[str]) -> str:
    h = "".join(f"<th>{html.escape(str(x))}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f'<div class="wrap"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def _f(x, nd=3) -> str:
    return "—" if x is None else f"{x:.{nd}f}"


def render(version: str, records: List[Dict[str, Any]], s: Dict[str, Any]) -> str:
    st0 = records[0]["settings"] if records else {}
    P = [f"<!doctype html><html lang='vi'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>Score trace {version}</title><style>{CSS}</style></head><body>",
         f"<h1>Phân phối điểm và lý do cắt chunk — {html.escape(version)}</h1>",
         f"<p class='mute'>Gold v2, {s['questions_scored']} câu chấm. Cài đặt: rel = {st0.get('rel')}, làn câu hỏi giữ {st0.get('keep')}, "
         f"reranker xem {st0.get('top_n')} đoạn đầu mỗi lượt tìm. Mỗi chunk mang <b>lý do đầu tiên</b> làm nó rơi, theo đúng thứ tự của production; "
         "quyết định tính lại khớp production ở mọi câu. <b>Chunk bằng chứng</b> = chunk chứa một trang bằng chứng của gold. Chạy từ cache: 0 GPU, 0 API.</p>"]

    P.append("<h2>1. Chunk bằng chứng của các báo cáo cần tìm: rơi ở đâu</h2>")
    tot = sum(s["evidence_chunks_by_status"].values()) or 1
    P.append(_t([[LABEL[k], s["evidence_chunks_by_status"].get(k, 0), f"{100 * s['evidence_chunks_by_status'].get(k, 0) / tot:.1f}%",
                  f"<span class='bar' style='width:{int(300 * s['evidence_chunks_by_status'].get(k, 0) / tot)}px'></span>"] for k in ORDER],
                ["Kết quả", "Số chunk bằng chứng", "%", ""]))

    P.append("<h2>2. Điểm Qwen của chunk và kết quả (báo cáo cần tìm)</h2><p class='mute'>Hàng = khoảng điểm Qwen (điểm cao nhất của chunk qua các lượt tìm). "
             "Bảng trên: chunk bằng chứng; bảng dưới: mọi chunk các lượt tìm đã xem.</p>")
    for key, title in (("evidence_chunks_by_qwen_bucket", "Chunk bằng chứng"), ("all_required_doc_chunks_by_qwen_bucket", "Mọi chunk")):
        m = s[key]
        P.append(f"<p><b>{title}</b></p>" + _t([[lbl] + [m.get(lbl, {}).get(k, 0) for k in ORDER] + [sum(m.get(lbl, {}).values())] for _, lbl in BUCKETS],
                                                 ["Điểm Qwen"] + [LABEL[k] for k in ORDER] + ["Tổng"]))

    P.append("<h2>3. Chunk bằng chứng bị rel cắt: điểm của chúng bằng bao nhiêu phần điểm cao nhất</h2>")
    rc = s["rel_ratio_of_evidence_cut_by_rel"]
    P.append(_t([[f"{k} – {float(k) + 0.1:.1f}", v] for k, v in rc.items()], ["Tỉ lệ Qwen / cao nhất của lượt tìm", "Số chunk"]) if rc else "<p>Không có.</p>")

    P.append("<h2>4. Theo số báo cáo câu hỏi cần</h2><p class='mute'>Trung bình mỗi báo cáo cần tìm: số chunk theo khoảng điểm Qwen, và kết quả.</p>")
    rows = []
    for n, g in s["by_required_docs"].items():
        d = max(g["docs"], 1)
        rows.append([f"{n} báo cáo", g["questions"], f"{100 * g['pass'] / max(g['questions'], 1):.1f}%"]
                    + [f"{g['chunks_bucket'].get(lbl, 0) / d:.1f}" for _, lbl in BUCKETS[:5]]
                    + [f"{g['status'].get(k, 0) / d:.1f}" for k in ORDER]
                    + [f"{g['tokens_used'] / max(g['questions'], 1):,.0f} / {g['tokens_cap'] / max(g['questions'], 1):,.0f}"]
                    + [" ".join(f"{LABEL[k]}: {v}" for k, v in sorted(g["evidence_status"].items(), key=lambda kv: ORDER.index(kv[0])) if k != "chosen") or "—"])
    P.append(_t(rows, ["Cần", "Câu", "page_compl"] + [f"Qwen {lbl}" for _, lbl in BUCKETS[:5]] + [LABEL[k] for k in ORDER]
                + ["Token dùng / trần (TB)", "Chunk bằng chứng bị cắt"]))

    P.append("<h2>5. Từng câu</h2><p class='mute'>Câu không đủ bằng chứng (FAIL) ở trên. Mỗi báo cáo: các chunk các lượt tìm đã xem, xếp theo điểm Qwen; "
             "nền vàng = chunk bằng chứng. <b>Hạng bước tìm đầu</b> = vị trí tốt nhất trong thứ tự dense + BM25 của các lượt tìm (reranker chỉ xem "
             "15 đoạn đầu mỗi lượt). <input id='q' placeholder='Lọc theo mã câu, công ty, chữ trong câu hỏi…' oninput='f()'></p>")
    for r in sorted(records, key=lambda r: (r["page_pass"] or not r["scored"], r["id"])):
        flag = "<span class='pass'>PASS</span>" if r["page_pass"] else ("<span class='fail'>FAIL</span>" if r["scored"] else "<span class='mute'>hành vi</span>")
        inner = [f"<p class='mute'>{html.escape(r['question'])}<br>{r['n_searches']} lượt tìm · chọn {r['n_chosen']} / trần {r['max_chunks']} đoạn · "
                 f"token {r['used_tokens']:,} / {r['max_tokens']:,}</p>"]
        for d in r["docs"]:
            tag = ("cần" if d["required"] else "không cần") + (", đã tìm" if d["searched"] else ", <b class='fail'>KHÔNG tìm</b>")
            cnt = Counter(c["status"] for c in d["chunks"])
            inner.append(f"<p><b>{html.escape(d['doc'])}</b> ({tag}; trang bằng chứng {d['evidence_pages'] or '—'}) — "
                         + ", ".join(f"{LABEL[k]} {cnt[k]}" for k in ORDER if cnt.get(k)) + "</p>")
            inner.append(
                "<div class='wrap'><table><thead><tr><th>#</th><th>Chunk</th><th>Trang</th><th>Hạng bước tìm đầu</th><th>Cosine</th><th>Qwen</th><th>Qwen / cao nhất</th><th>Token</th><th>Kết quả</th></tr></thead><tbody>"
                + "".join(f"<tr class='{'ev' if c['evidence'] else ''}'><td>{i}</td><td>{html.escape(c['chunk'])}</td><td>{c['pages']}</td><td>{c.get('first_stage_rank') or '—'}</td><td>{_f(c['dense'])}</td>"
                          f"<td>{_f(c['qwen'])}</td><td>{_f(c['rel'], 2)}</td><td>{c['tokens'] if c['tokens'] is not None else '—'}</td>"
                          f"<td class='s-{c['status']}'>{LABEL[c['status']]}</td></tr>"
                          for i, c in enumerate(d["chunks"], 1) if i <= 15 or c["evidence"])  # evidence chunks always shown
                + (f"<tr><td colspan='9' class='mute'>… {sum(1 for i, c in enumerate(d['chunks'], 1) if i > 15 and not c['evidence'])} chunk khác không hiện</td></tr>"
                   if len(d["chunks"]) > 15 else "")
                + "</tbody></table></div>")
        key = html.escape(f"{r['id']} {r['question']} {' '.join(d['doc'] for d in r['docs'])}".lower())
        P.append(f"<details data-k=\"{key}\"><summary>{flag} <b>{r['id']}</b> · {r['split']} · {r['structure']} · cần {r['n_required']} báo cáo</summary>{''.join(inner)}</details>")
    P.append("<script>function f(){const v=document.getElementById('q').value.toLowerCase();"
             "document.querySelectorAll('details[data-k]').forEach(d=>{d.style.display=d.dataset.k.includes(v)?'':'none'})}</script></body></html>")
    return "".join(P)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v4_winrank10_chandra", choices=sorted(VERSIONS))
    build(ap.parse_args().version)


if __name__ == "__main__":
    main()
