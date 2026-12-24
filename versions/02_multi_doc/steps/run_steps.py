"""One-factor steps between the multi-doc milestones (v0b -> v1 -> v2 -> v3 -> v4) and leave-one-out from v4.

Every step changes exactly one factor against the step it names as its base, so its +fixed / -broken (exact sign test, paired bootstrap 95 % CI)
is that factor's contribution at that point of the chain. The chain depends on the order the factors are added; the leave-one-out rows
(each factor removed from v4 alone) show the contribution inside the final system. Plans come from the locked snapshot (0 API); the settings
are the production ones of backend/app/core/config.py, set per step (no backend change).

The last step of each chain must give exactly its milestone (p3 = v1, s6 = v2, t5 = v3, u2 = v4): checked on every run.

  --mode replay : 0 GPU (fails on a missing rerank pair)
  --mode probe  : 0 GPU, counts the rerank pairs still missing per step (snapshot + historical caches)
  --mode live   : scores the missing pairs on REMOTE_GPU_URL and saves them to _shared/snapshots/ (then replay works)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

HERE = Path(__file__).resolve().parent
MULTI = HERE.parent
sys.path.insert(0, str(MULTI))
sys.path.insert(0, str(MULTI.parent))

from _multi_common import run_multidoc_version_async  # noqa: E402
from _shared.manifest import write_manifest  # noqa: E402
from _shared.manifest import git_commit  # noqa: E402
from _shared.stats import compare_binary_runs  # noqa: E402

OUT = HERE / "results"

# v2 (Q13af, before TK-49) written out in full, so a later change of the production defaults does not move the steps
V2 = {
    "MULTIDOC_DENSE_WEIGHT": 0.7, "MULTIDOC_RERANK_TOP_N": 15, "MULTIDOC_QUESTION_KEEP": 3, "MULTIDOC_REL_THRESHOLD": 0.5,
    "MULTIDOC_MIN_CHUNKS": 10, "MULTIDOC_CHUNKS_PER_FILE": 4, "MULTIDOC_PLANNED_MAX_TOKENS": 8192, "MULTIDOC_TOKEN_UNIT": "stored",
    "MULTIDOC_QUESTION_LANE_PER_DOC": False, "MULTIDOC_QUESTION_LANE_ALL": True, "RERANK_WINDOWS_ENABLED": False, "RERANK_WINDOW_MIN_TOKENS": 600, "RERANK_WINDOW_TOP_K": 15,
}
# s0: the production path with v1's choices (dense only, Qwen head 8, 6 chunks, no rel filter, no token cap, no question lane, no R5)
S0 = {**V2, "MULTIDOC_DENSE_WEIGHT": 1.0, "MULTIDOC_RERANK_TOP_N": 8, "MULTIDOC_QUESTION_KEEP": 0, "MULTIDOC_REL_THRESHOLD": 0.0,
      "MULTIDOC_MIN_CHUNKS": 6, "MULTIDOC_CHUNKS_PER_FILE": 0, "MULTIDOC_PLANNED_MAX_TOKENS": 10**9}
V3 = {**V2, "MULTIDOC_REL_THRESHOLD": 0.2, "MULTIDOC_MIN_CHUNKS": 60, "MULTIDOC_TOKEN_UNIT": "cl100k", "MULTIDOC_PLANNED_MAX_TOKENS": 13000,
      "MULTIDOC_QUESTION_LANE_PER_DOC": True, "RERANK_WINDOWS_ENABLED": True}
V4 = {**V3, "RERANK_WINDOW_TOP_K": 10}

ST, CH = "st1024", "st1024_chandra"


def _b(sid, base, factor, settings, *, r5=True, chunks=ST, milestone=None, group="chain"):
    return {"id": sid, "base": base, "factor": factor, "variant": "backend", "overrides": settings, "r5": r5, "chunks": chunks,
            "milestone": milestone, "group": group}


def _v1(sid, base, factor, lanes, milestone=None):
    return {"id": sid, "base": base, "factor": factor, "variant": "v1_planner_baseline", "v1_lanes": lanes, "chunks": ST,
            "milestone": milestone, "group": "chain"}


STEPS: List[Dict[str, Any]] = [
    # (i) v0b -> v1: what the planner brings (v1's search code)
    _v1("p1", "v0b", "Tìm riêng trong từng báo cáo (câu hỏi gốc × mọi báo cáo, chưa có planner)", "question_scope"),
    _v1("p2", "p1", "Planner chọn báo cáo (vẫn tìm bằng câu hỏi gốc)", "question_planned"),
    _v1("p3", "p2", "Câu hỏi con của planner", "plan", milestone="v1_planner_baseline"),
    # (ii) v1 -> v2
    _b("s0", "p3", "Đường code production với lựa chọn của v1 (thứ tự Qwen thuần thay cho trộn RRF)", S0, r5=False),
    _b("s1", "s0", "Thêm BM25 (0,7 dense + 0,3 BM25)", {**S0, "MULTIDOC_DENSE_WEIGHT": 0.7}, r5=False),
    _b("s2", "s1", "Reranker xem 15 đoạn đầu mỗi lượt tìm (thay vì 8)", {**S0, "MULTIDOC_DENSE_WEIGHT": 0.7, "MULTIDOC_RERANK_TOP_N": 15}, r5=False),
    _b("s3", "s2", "Thêm làn câu hỏi gốc trên mọi báo cáo đã chọn (giữ 3 đoạn)",
       {**S0, "MULTIDOC_DENSE_WEIGHT": 0.7, "MULTIDOC_RERANK_TOP_N": 15, "MULTIDOC_QUESTION_KEEP": 3}, r5=False),
    _b("s4", "s3", "Thêm làn R5 (báo cáo được nêu tên mà planner bỏ sót)",
       {**S0, "MULTIDOC_DENSE_WEIGHT": 0.7, "MULTIDOC_RERANK_TOP_N": 15, "MULTIDOC_QUESTION_KEEP": 3}),
    _b("s5a", "s4", "Thêm chỗ: max(10, 4 × số báo cáo) đoạn thay vì 6 (chưa giới hạn token)",
       {**V2, "MULTIDOC_REL_THRESHOLD": 0.0, "MULTIDOC_PLANNED_MAX_TOKENS": 10**9}),
    _b("s5b", "s5a", "Giới hạn 8.192 token (đếm theo token lưu kèm đoạn)", {**V2, "MULTIDOC_REL_THRESHOLD": 0.0}),
    _b("s6", "s5b", "Bộ lọc rel 0,5 (bỏ đoạn dưới 50 % điểm Qwen tốt nhất của lượt tìm)", V2, milestone="v2_planner_q13af_rel50"),
    # (iii) v2 -> v3 (TK-49)
    _b("t1", "s6", "rel 0,5 → 0,2", {**V2, "MULTIDOC_REL_THRESHOLD": 0.2}),
    _b("t2", "t1", "Trần số đoạn 10 → 60 (gần như bỏ trần)", {**V2, "MULTIDOC_REL_THRESHOLD": 0.2, "MULTIDOC_MIN_CHUNKS": 60}),
    _b("t3a", "t2", "Đếm token như lời gọi trả lời (cl100k + dòng đầu đoạn), vẫn 8.192",
       {**V2, "MULTIDOC_REL_THRESHOLD": 0.2, "MULTIDOC_MIN_CHUNKS": 60, "MULTIDOC_TOKEN_UNIT": "cl100k"}),
    _b("t3b", "t3a", "Ngân sách 8.192 → 13.000 token",
       {**V2, "MULTIDOC_REL_THRESHOLD": 0.2, "MULTIDOC_MIN_CHUNKS": 60, "MULTIDOC_TOKEN_UNIT": "cl100k", "MULTIDOC_PLANNED_MAX_TOKENS": 13000}),
    _b("t4", "t3b", "Thêm làn câu hỏi gốc trong từng báo cáo đã chọn", {**V3, "RERANK_WINDOWS_ENABLED": False}),
    _b("t5", "t4", "Cửa sổ rerank cho đoạn chữ dài > 600 token (15 đoạn đầu)", V3, milestone="v3_tk49_prod"),
    # (iv) v3 -> v4
    _b("u1", "t5", "Cửa sổ rerank chỉ cho 10 đoạn đầu (winrank K = 10)", V4),
    _b("u2", "u1", "Kho đoạn Chandra (sửa trang scan / bảng hỏng)", V4, chunks=CH, milestone="v4_winrank10_chandra"),
    # (v) leave-one-out from v4: each row removes one factor, compared with v4 (u2)
    _b("x_bm25", "u2", "Bỏ BM25 (chỉ dense)", {**V4, "MULTIDOC_DENSE_WEIGHT": 1.0}, chunks=CH, group="loo"),
    _b("x_r5", "u2", "Bỏ làn R5", V4, r5=False, chunks=CH, group="loo"),
    _b("x_qlane", "u2", "Bỏ làn câu hỏi gốc trên mọi báo cáo", {**V4, "MULTIDOC_QUESTION_KEEP": 0}, chunks=CH, group="loo"),
    _b("x_doclane", "u2", "Bỏ làn câu hỏi gốc trong từng báo cáo", {**V4, "MULTIDOC_QUESTION_LANE_PER_DOC": False}, chunks=CH, group="loo"),
    _b("x_windows", "u2", "Bỏ cửa sổ rerank", {**V4, "RERANK_WINDOWS_ENABLED": False}, chunks=CH, group="loo"),
    _b("x_rel", "u2", "rel 0,2 → 0,5", {**V4, "MULTIDOC_REL_THRESHOLD": 0.5}, chunks=CH, group="loo"),
    _b("x_budget", "u2", "13.000 → 8.192 token", {**V4, "MULTIDOC_PLANNED_MAX_TOKENS": 8192}, chunks=CH, group="loo"),
    _b("x_rerank", "u2", "Bỏ reranker (thứ tự bước tìm đầu)", {**V4, "MULTIDOC_RERANK_TOP_N": 0}, chunks=CH, group="loo"),
]
# Leave-one-out of the Chandra store is u1 against u2 (no extra run).
MILESTONE_DIRS = {"v0b": ("v0_shared_no_planner/old", "per_question_v0b_dense_qwen.jsonl")}


def _milestone_rows(name: str) -> List[Dict[str, Any]]:
    d, f = MILESTONE_DIRS.get(name, (name, "per_question.jsonl"))
    with open(MULTI / d / "results" / f, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _rows(sid: str) -> List[Dict[str, Any]]:
    if sid in MILESTONE_DIRS:
        return _milestone_rows(sid)
    with open(OUT / sid / "per_question.jsonl", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _scored(rows):
    return [r for r in rows if "page" in r]


def compare(new_rows, base_rows) -> Dict[str, Any]:
    out = {}
    for name, fn in (("page_compl", lambda r: r["page"]["comp"]), ("strict_compl", lambda r: r["strict"]["comp"]),
                     ("ctx_slot", lambda r: r["context_cov"]["slot_anypage_compl"])):
        c = compare_binary_runs(_scored(new_rows), _scored(base_rows), metric_fn=fn)
        out[name] = {k: c[k] for k in ("base_pct", "new_pct", "diff_pp", "ci95", "fixed", "broken", "p_value", "fixed_ids", "broken_ids")}
    return out


async def run_step(step: Dict[str, Any], mode: str, url: str) -> Dict[str, Any]:
    res = await run_multidoc_version_async(
        version_dir=None, version_id=f"step_{step['id']}", variant=step["variant"], chunk_method=step["chunks"], mode=mode, remote_url=url,
        save_snapshot=(mode == "live"), overrides=step.get("overrides"), r5_lane=step.get("r5", True), v1_lanes=step.get("v1_lanes", "plan"),
        log_path=OUT / step["id"] / ("run_probe.log" if mode == "probe" else "run.log"),
    )
    return res


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("replay", "probe", "live"), default="replay")
    ap.add_argument("--url", default="")
    ap.add_argument("--only", nargs="*", default=None)
    args = ap.parse_args()

    steps = [s for s in STEPS if not args.only or s["id"] in args.only]
    probe: Dict[str, Any] = {}
    OUT.mkdir(parents=True, exist_ok=True)
    overall = OUT / ("steps_probe.log" if args.mode == "probe" else "steps_run.log")  # one line per step; each step's detail is in <step>/run.log
    t_all = time.perf_counter()
    with open(overall, "w", encoding="utf-8") as fh:
        fh.write(f"one-factor steps | mode {args.mode} | commit {git_commit()} | {time.strftime('%Y-%m-%d %H:%M:%S')} | {len(steps)} steps\n")

    def note(line: str) -> None:
        print(line, flush=True)
        with open(overall, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    for st in steps:
        t0 = time.perf_counter()
        res = asyncio.run(run_step(st, args.mode, args.url))
        if args.mode == "probe":
            probe[st["id"]] = {"missing_pairs": res["missing_pairs"], "used_pairs": res["used_pairs"]}
            note(f"[probe] {st['id']:10s} missing {res['missing_pairs']:6d} / used {res['used_pairs']:6d} | {st['factor']}")
            continue
        rows = next(iter(res["per_question"].values()))
        d = OUT / st["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "metrics.json").write_text(json.dumps({"step": {k: v for k, v in st.items()}, "summary": res["metrics"]["summary"]},
                                                   indent=2, ensure_ascii=False), encoding="utf-8")
        with open(d / "per_question.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        write_manifest(d / "run_manifest.json", version_id=f"step_{st['id']}", track="multi_doc_step", mode=args.mode, config=st, inputs={},
                       outputs={"metrics": str(d / "metrics.json")})
        a = res["metrics"]["summary"]["all"]
        base_rows = _rows(st["base"]) if st["base"] in MILESTONE_DIRS or (OUT / st["base"] / "per_question.jsonl").exists() else None
        vs = compare(rows, base_rows)["page_compl"] if base_rows else None
        line = (f"[{st['id']:10s}] page_compl {a['page_compl_pct']:6.2f} ({a['page_compl_cnt']}) ctx_slot {a['ctx_slot_pct']:6.2f}"
                + (f" | vs {st['base']}: {vs['diff_pp']:+.2f} pp +{vs['fixed']}/-{vs['broken']}" if vs else "")
                + f" | {time.perf_counter() - t0:.0f} s | {st['factor']}")
        if st.get("milestone"):
            same = [r["chunks"] for r in rows] == [r["chunks"] for r in _milestone_rows(st["milestone"])]
            line += f" | = {st['milestone']}: {'EXACT' if same else 'MISMATCH'}"
            if not same:
                note(line)
                raise SystemExit(f"{st['id']} must reproduce {st['milestone']} chunk for chunk")
        note(line)
    note(f"done: {len(steps)} steps in {time.perf_counter() - t_all:.0f} s; details in steps/results/<step>/run.log")

    if args.mode == "probe":
        (OUT / "probe_missing_pairs.json").parent.mkdir(parents=True, exist_ok=True)
        (OUT / "probe_missing_pairs.json").write_text(json.dumps(probe, indent=2), encoding="utf-8")
        print(f"[probe] total missing (sum over steps, pairs may repeat across steps): {sum(v['missing_pairs'] for v in probe.values())}")
        return

    # Paired comparison of every step with its base (only steps with results on disk)
    table = []
    for st in STEPS:
        if not (OUT / st["id"] / "per_question.jsonl").exists():
            continue
        base_ok = st["base"] in MILESTONE_DIRS or (OUT / st["base"] / "per_question.jsonl").exists()
        m = json.loads((OUT / st["id"] / "metrics.json").read_text(encoding="utf-8"))["summary"]
        table.append({"id": st["id"], "base": st["base"], "group": st["group"], "factor": st["factor"], "milestone": st.get("milestone"),
                      "summary": m, "vs_base": compare(_rows(st["id"]), _rows(st["base"])) if base_ok else None})
    (OUT / "steps_summary.json").write_text(json.dumps(table, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[saved] {OUT / 'steps_summary.json'} ({len(table)} steps)")


if __name__ == "__main__":
    main()
