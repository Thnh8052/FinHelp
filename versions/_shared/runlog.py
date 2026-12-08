"""Detailed run log for every version / step: one `run.log` next to its metrics.json.

File (everything): run id, mode, commit, time; the configuration; every input (path, size, sha256, lines); cache use (rerank pairs and query
vectors from the cache, scored on the GPU, missing); one line per question; the backend's own log lines (e.g. "Planned search ..."); the
summary and the elapsed time. Console: only the header, cache and summary lines (the per-question lines and backend lines go to the file).
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .datasets import sha256_file
from .manifest import git_commit

BACKEND_LOGGER = "datn_finance"
TZ = dt.timezone(dt.timedelta(hours=7))


def _describe(v: Any) -> str:
    """An input: a file as path + size + sha256 (+ lines for text data), a folder as path + file count, anything else as is."""
    if isinstance(v, Path):
        if v.is_file():
            size = v.stat().st_size
            desc = f"{v}  ({size / 1e6:.2f} MB, sha256 {sha256_file(v)[:16]}"
            if v.suffix in (".jsonl", ".txt", ".csv"):
                with open(v, "rb") as f:
                    desc += f", {sum(1 for _ in f):,} lines"
            return desc + ")"
        if v.is_dir():
            return f"{v}  (folder, {sum(1 for p in v.rglob('*') if p.is_file()):,} files)"
        return f"{v}  (MISSING)"
    return str(v)


class RunLog:
    def __init__(self, path: Path, run_id: str, mode: str, *, console: bool = True):
        self.path, self.run_id, self.mode = Path(path), run_id, mode
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.log = logging.getLogger(f"versions.{run_id}")
        self.log.setLevel(logging.DEBUG)
        self.log.propagate = False
        self._file = logging.FileHandler(self.path, mode="w", encoding="utf-8")
        self._file.setFormatter(logging.Formatter("%(asctime)s | %(message)s", "%H:%M:%S"))
        self._file.setLevel(logging.DEBUG)
        self.log.addHandler(self._file)
        self._console = None
        if console:
            self._console = logging.StreamHandler()
            self._console.setFormatter(logging.Formatter(f"[{run_id}] %(message)s"))
            self._console.setLevel(logging.INFO)
            self.log.addHandler(self._console)
        # backend lines (one per planned search) go to the file only, not to the console
        self._backend = logging.getLogger(BACKEND_LOGGER)
        self._backend_prop, self._backend_level = self._backend.propagate, self._backend.level
        self._backend.propagate = False
        self._backend.setLevel(logging.INFO)
        self._backend.addHandler(self._file)
        self.t0 = time.perf_counter()
        self.n_questions = 0

    # ---------------------------------------------------------------- context manager
    def __enter__(self) -> "RunLog":
        self.section(f"RUN {self.run_id}")
        self.info(f"mode = {self.mode} ({'cache only: 0 GPU, 0 API' if self.mode == 'replay' else 'cache + historical caches, nothing scored' if self.mode == 'probe' else 'GPU for what the cache lacks'})")
        self.info(f"started = {dt.datetime.now(TZ).isoformat(timespec='seconds')}")
        self.info(f"code commit = {git_commit()}")
        self.info(f"log file = {self.path}")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is not None:
            self.log.error(f"FAILED after {time.perf_counter() - self.t0:.1f} s: {exc_type.__name__}: {exc}")
        self.close()

    def close(self) -> None:
        self._backend.removeHandler(self._file)
        self._backend.propagate = self._backend_prop
        self._backend.setLevel(self._backend_level)
        for h in (self._file, self._console):
            if h is not None:
                self.log.removeHandler(h)
                h.close()

    # ---------------------------------------------------------------- writers
    def info(self, msg: str) -> None:
        self.log.info(msg)

    def detail(self, msg: str) -> None:
        """File only."""
        self.log.debug(msg)

    def section(self, title: str) -> None:
        self.log.info(f"===== {title} " + "=" * max(3, 70 - len(title)))

    def config(self, cfg: Dict[str, Any], title: str = "configuration") -> None:
        self.section(title)
        for k, v in cfg.items():
            self.info(f"  {k} = {v}")

    def inputs(self, inputs: Dict[str, Any]) -> None:
        self.section("inputs")
        for k, v in inputs.items():
            self.info(f"  {k}: {_describe(v)}")

    def cache(self, name: str, store: Any) -> None:
        """A QwenScoreStore (or anything with hits / missing / scored_live / loaded)."""
        hits, miss = getattr(store, "hits", 0), len(getattr(store, "missing", ()) or ())
        live, loaded = getattr(store, "scored_live", 0), getattr(store, "loaded", None)
        snap = getattr(store, "in_snapshot", None)
        self.info(f"  cache {name}: lookups answered from cache {hits:,} | scored on GPU {live:,} | missing {miss:,}"
                  + (f" | pairs available {loaded:,}" if loaded is not None else "") + (f" (locked snapshot {snap:,})" if snap is not None else ""))

    def question(self, line: str) -> None:
        self.n_questions += 1
        self.log.debug(f"  Q {line}")

    def summary(self, items: Dict[str, Any], title: str = "summary") -> None:
        self.section(title)
        for k, v in items.items():
            self.info(f"  {k} = {v}")
        self.info(f"  questions logged = {self.n_questions} | elapsed = {time.perf_counter() - self.t0:.1f} s")


class NullLog:
    """Same calls as RunLog, writes nothing (in-memory runs such as stability_3runs)."""

    def __getattr__(self, name: str):
        return lambda *a, **k: None


# -------------------------------------------------------------------- per-question lines
def _mark(ok: Any) -> str:
    return "PASS" if ok else "FAIL"


def fmt_multi_row(r: Dict[str, Any]) -> str:
    """One Gold v2 question: routing, documents searched vs required, budget, outcome, and where each missing evidence page was lost."""
    head = f"{r['id']} {r.get('split', '?')} {r.get('structure', '?')} | routing={r.get('routing')} plan={r.get('plan_len')}"
    S, R = list(r.get("docs_searched") or []), list(r.get("docs_required") or [])
    docs = ""
    if R or S:
        miss, extra = [d for d in R if d not in S], [d for d in S if d not in R]
        docs = f" | docs searched={len(S)} required={len(R)} {'FULL' if not miss else 'MISSING=[' + ','.join(miss) + ']'}" + (f" extra=[{','.join(extra)}]" if extra else "")
    cost = f" | chunks={r.get('n_chunks')} tok={r.get('ctx_tokens_cl100k')} pairs={r.get('asked_pairs')}"
    if "page" not in r:
        return head + docs + cost + " | behaviour question (no evidence to score)"
    lost = list(dict.fromkeys(f"{it['doc']} p{it['page']} ({it['stage']})" for it in r["page"].get("items", []) if not it.get("covered")))
    out = (f" | page={_mark(r['page']['comp'])} strict={_mark(r['strict']['comp'])} slot={_mark(r['context_cov'].get('slot_anypage_compl'))}"
           + (f" | lost: {'; '.join(lost)}" if lost else ""))
    return head + docs + cost + out


def fmt_single_row(qid: str, by_stage: Dict[str, Dict[str, Any]]) -> str:
    """One FinanceBench question across the stages of a version: first strict hit rank and compl@6 per stage."""
    any_row = next(iter(by_stage.values()))
    head = f"{qid} {any_row.get('doc_name')} {any_row.get('question_type')} ev_pages={any_row.get('ev_pages')}"
    parts = [f"{s}: rank={r.get('strict_first_rank') or '-'} compl6={_mark(r.get('compl6'))}" for s, r in by_stage.items()]
    return head + " | " + " | ".join(parts)


def log_fb150_summary(log: Any, stages: Dict[str, Dict[str, Any]], title: str = "summary") -> None:
    """One line per stage / variant of a FinanceBench store summary (paper metric, strict metric, context, cost)."""
    items = {}
    for name, s in stages.items():
        pm, st, cx, dg, bu = s["paper_metric"], s["strict_metric"], s["context_metric"], s["paper_vs_strict_diagnostics"], s["budget"]
        pairs = (s.get("rerank") or {}).get("rerank_pairs_per_q")
        items[name] = (f"std R@6 {pm['std_R@6']}% R@10 {pm['std_R@10']}% | strict R@6 {st['strict_R@6']}% compl@6 {st['compl@6']}% "
                       f"(multi-page {st['compl@6_multi']}%) MRR@10 {st['MRR@10']} nDCG@6 {st['nDCG@6']} | ctxU50 {cx['ctx_union_50']}% | "
                       f"clipped@6 {dg['boundary_clipped_hits_k6']} | tokens@6 {bu['ctx_tok@6']}" + (f" | rerank pairs/q {pairs}" if pairs is not None else ""))
    log.summary(items, title=title)


def log_single_stages(log: RunLog, rows_by_stage: Dict[str, List[Dict[str, Any]]]) -> None:
    stages = list(rows_by_stage)
    for i, r in enumerate(rows_by_stage[stages[0]]):
        log.question(fmt_single_row(r["id"], {s: rows_by_stage[s][i] for s in stages}))


# -------------------------------------------------------------------- drift report for run_all_verify
def diff_paths(before: Any, after: Any, prefix: str = "", limit: int = 30) -> List[str]:
    """Every value measured before that changed after (`a.b.c: old -> new`); keys added after are not a change."""
    out: List[str] = []

    def walk(b: Any, a: Any, p: str) -> None:
        if len(out) >= limit:
            return
        if isinstance(b, dict):
            if not isinstance(a, dict):
                out.append(f"{p}: {b!r:.60} -> {a!r:.60}")
                return
            for k, v in b.items():
                walk(v, a.get(k, "<missing>") if isinstance(a, dict) else a, f"{p}.{k}" if p else str(k))
        elif b != a:
            out.append(f"{p}: {b} -> {a}")

    walk(before, after, prefix)
    return out


def iter_lines(path: Path, n: int) -> Iterable[str]:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    return lines[-n:]
