"""Unified retrieval metrics for both tracks:
- Single-Doc FB150: Paper Metric (std R@1/4/6/10, MRR, R@4096tok) + Strict Thesis Metric (strict R@k, compl@6, MRR@10, nDCG@6) + Context Coverage (ctx_*).
- Multi-Doc Gold v2: page/strict compl (All/Dev/Test), page_R, full_doc_hit, loss_stage, context coverage (ctx_doc/ctx_slot), and 13 behavior questions.

Self-contained under versions/_shared/ with zero imports from experiments/scripts/.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from .datasets import doc_company, nd, norm_company

_WTOK_RE = re.compile(r"[a-z0-9$%.\-]+")
_NUM_TOKEN_RE = re.compile(r"\(?\$?\d[\d,]*(?:\.\d+)?\)?")
_COUNT_RE = re.compile(r"^(one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)
_YEAR_ONLY_RE = re.compile(r"^(?:19|20)\d{2}$")
_GENERIC_SLOT_WORDS = {
    "company", "fiscal", "year", "ended", "total", "million", "millions", "billion", "billions",
    "thousand", "thousands", "percent", "percentage", "usd", "amount", "fy2014", "fy2015", "fy2016",
    "fy2017", "fy2018", "fy2019", "fy2020", "fy2021", "fy2022", "fy2023",
}


def wtoks(text: str) -> Set[str]:
    return {
        w.strip(".-")
        for w in _WTOK_RE.findall(str(text or "").lower().replace(",", " ").replace("|", " "))
        if (any(c.isdigit() for c in w) or len(w) >= 5) and len(w.strip(".-")) >= 2
    }


def norm_text(s: str) -> str:
    s = str(s or "").lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"').replace("&amp;", "&")
    s = re.sub(r"(?<=\w)- (?=\w)", "-", s).replace("|", " ")
    s = re.sub(r"\$\s+(?=\d)", "$", s)
    s = re.sub(r"(?<=\d)\s+%", "%", s)
    return re.sub(r"\s+", " ", s).strip()


# --------------------------------------------------------------------------- Paper vs Strict hit rules (FB150)

def chunk_pages(chunk: Dict[str, Any]) -> Set[int]:
    pages = {int(p) for p in (chunk.get("source_pages") or []) if isinstance(p, int) or str(p).isdigit()}
    pn = chunk.get("page_num")
    if isinstance(pn, int):
        pages.add(pn)
    return pages


def is_paper_std_hit(
    chunk: Dict[str, Any],
    target_doc: str,
    ev_pages: Set[int],
    ev_texts: Sequence[str],
) -> bool:
    """Exact paper hit rule (hit_rule.py): right filing AND (any overlapping page OR >=30-char evidence substring)."""
    if nd(chunk.get("doc_id")) != nd(target_doc):
        return False
    if chunk_pages(chunk) & ev_pages:
        return True
    cleaned_chunk: Optional[str] = None
    for ev in ev_texts:
        if not ev:
            continue
        cleaned_ev = "".join(ev.split())[:60]
        if len(cleaned_ev) < 30:
            continue
        if cleaned_chunk is None:
            cleaned_chunk = "".join(str(chunk.get("text", "")).split())
        if cleaned_ev in cleaned_chunk:
            return True
    return False


def strict_hit_pages(chunk: Dict[str, Any], target_doc: str, ev_pages: Set[int], min_share: float = 0.30) -> List[int]:
    """Pages in ev_pages that supply >= min_share of the chunk's page-attributed tokens."""
    if nd(chunk.get("doc_id")) != nd(target_doc):
        return []
    ptok = chunk.get("page_tok") or {}
    if ptok:
        denom = max(1, sum(int(v) for v in ptok.values()))
        return [int(p) for p, v in ptok.items() if int(p) in ev_pages and int(v) / denom >= min_share]
    pages = chunk_pages(chunk)
    if len(pages) == 1:
        p = next(iter(pages))
        return [p] if p in ev_pages else []
    return []


# --------------------------------------------------------------------------- Context-level coverage (page-agnostic)

def _extract_distinct_numbers(text: str) -> List[str]:
    out = []
    for m in _NUM_TOKEN_RE.findall(text or ""):
        core = m.strip("()$ ").replace(",", "")
        if not core or _YEAR_ONLY_RE.match(core):
            continue
        if len(core.replace(".", "")) >= 2:
            out.append(core)
    return list(dict.fromkeys(out))


def _chunk_has_numbers_and_context(chunk_norm: str, chunk_wtoks: Set[str], ev_nums: Sequence[str], anchor_words: Set[str]) -> bool:
    if not ev_nums or not anchor_words:
        return False
    for num in ev_nums:
        if "." in num:
            pat = re.compile(r"(?<![\d.,])" + re.escape(num) + r"(?![\d])")
        else:
            with_commas = f"{int(num):,}" if num.isdigit() else num
            pat = re.compile(r"(?<![\d.,])(?:" + re.escape(num) + r"|" + re.escape(with_commas) + r")(?![\d]|[.,]\d)")
        if not pat.search(chunk_norm):
            return False
    return len(anchor_words & chunk_wtoks) >= min(2, len(anchor_words))


def eval_fb150_question_context(q: Dict[str, Any], retrieved_chunks: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    evs = [e for e in (q.get("evidence") or []) if "evidence_text" in e]
    if not evs:
        return {"items": 0, "same_doc_anypage_50": True, "same_doc_union_50": True, "same_doc_union_80": True, "same_company_anyfiling_cov": True}
    q_comp = doc_company(q.get("doc_name", "")) or norm_company(q.get("company", ""))
    q_comp_alias = norm_company(q.get("company", ""))
    by_wtoks = [wtoks(c["text"]) for c in retrieved_chunks]
    by_norm = [norm_text(c["text"]) for c in retrieved_chunks]
    q_anchor_fallback = {
        w for w in wtoks((q.get("question") or "") + " " + (q.get("justification") or ""))
        if not any(ch.isdigit() for ch in w) and w not in _GENERIC_SLOT_WORDS
    }

    doc_any_50, doc_union_50, doc_union_80, comp_cov = [], [], [], []
    for ev in evs:
        ev_txt = ev.get("evidence_text") or ""
        et = wtoks(ev_txt)
        if not et:
            doc_any_50.append(True); doc_union_50.append(True); doc_union_80.append(True); comp_cov.append(True)
            continue
        target_doc = nd(ev.get("doc_name") or q.get("doc_name", ""))
        same_doc_idx = [i for i, c in enumerate(retrieved_chunks) if nd(c["doc_id"]) == target_doc]
        same_comp_idx = [
            i for i, c in enumerate(retrieved_chunks)
            if doc_company(c["doc_id"]) in (q_comp, q_comp_alias) or nd(c["doc_id"]) == target_doc
        ]
        thr = 1.0 if len(et) < 6 else 0.50
        best_single = max((len(et & by_wtoks[i]) / len(et) for i in same_doc_idx), default=0.0)
        doc_u = set().union(*(by_wtoks[i] for i in same_doc_idx)) if same_doc_idx else set()
        doc_u_cov = len(et & doc_u) / len(et)
        doc_any_50.append(best_single >= thr)
        doc_union_50.append(doc_u_cov >= thr)
        doc_union_80.append(doc_u_cov >= 0.80)

        comp_u = set().union(*(by_wtoks[i] for i in same_comp_idx)) if same_comp_idx else set()
        ok_comp = (len(et & comp_u) / len(et)) >= thr
        if not ok_comp and same_comp_idx:
            ev_nums = _extract_distinct_numbers(ev_txt)
            if 1 <= len(ev_nums) <= 4:
                anchors = {w for w in et if not any(ch.isdigit() for ch in w) and w not in _GENERIC_SLOT_WORDS} or q_anchor_fallback
                ok_comp = any(_chunk_has_numbers_and_context(by_norm[i], by_wtoks[i], ev_nums, anchors) for i in same_comp_idx)
        comp_cov.append(ok_comp)

    return {
        "items": len(evs),
        "same_doc_anypage_50": all(doc_any_50),
        "same_doc_union_50": all(doc_union_50),
        "same_doc_union_80": all(doc_union_80),
        "same_company_anyfiling_cov": all(comp_cov),
    }


def eval_fb150_rankings(
    ranked_indices: Sequence[Sequence[int]],
    chunks: Sequence[Dict[str, Any]],
    gold: Sequence[Dict[str, Any]],
    *,
    primary_k: int = 6,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Evaluate FB150 with BOTH Paper Metric (std) and Strict Thesis Metric + Context Coverage."""
    assert len(ranked_indices) == len(gold)
    rows: List[Dict[str, Any]] = []
    multi_mask: List[bool] = []

    for qi, gq in enumerate(gold):
        target_doc = nd(gq["doc_name"])
        evs = gq.get("evidence") or []
        ev_pages = {int(e["evidence_page_num"]) + 1 for e in evs if "evidence_page_num" in e}
        ev_texts = [e.get("evidence_text") or "" for e in evs]
        order = [int(i) for i in ranked_indices[qi] if int(i) >= 0]

        # 1) Paper Metric (std hit)
        std_first_rank: Optional[int] = None
        std_tok_cum = 0
        std_hit_4096 = False
        for rank, idx in enumerate(order, 1):
            c = chunks[idx]
            hit = is_paper_std_hit(c, target_doc, ev_pages, ev_texts)
            if hit and std_first_rank is None:
                std_first_rank = rank
            std_tok_cum += c["token_count"]
            if std_tok_cum <= 4096 and hit:
                std_hit_4096 = True

        # 2) Strict Thesis Metric (>=30% token share per page)
        strict_page_first: Dict[int, int] = {}
        gain_k: List[int] = []
        for rank, idx in enumerate(order, 1):
            c = chunks[idx]
            new_pages = [p for p in strict_hit_pages(c, target_doc, ev_pages) if p not in strict_page_first]
            for p in new_pages:
                strict_page_first[p] = rank
            if rank <= primary_k:
                gain_k.append(1 if new_pages else 0)

        strict_first_rank = min(strict_page_first.values()) if strict_page_first else None
        cov_k = {p for p, r in strict_page_first.items() if r <= primary_k}
        dcg = sum(g / math.log2(r + 1) for r, g in enumerate(gain_k, 1))
        idcg = sum(1.0 / math.log2(r + 1) for r in range(1, min(len(ev_pages), primary_k) + 1)) if ev_pages else 1.0
        ndcg_k = dcg / idcg if idcg > 0 else 0.0

        top_chunks = [chunks[idx] for idx in order[:primary_k]]
        doc_hit_k = any(nd(c["doc_id"]) == target_doc for c in top_chunks)
        # Page + text rule (same as Gold v2 'page', added 04/12/2026): every evidence item needs a top-k chunk of the right filing with text from its
        # page that holds >= 50 % of the item's distinctive words; an item with < 6 distinctive words needs the page only.
        pt_items = [(int(e["evidence_page_num"]) + 1, wtoks(e.get("evidence_text") or "")) for e in evs if "evidence_page_num" in e]
        top_wtoks = [wtoks(c.get("text", "")) for c in top_chunks]
        compl_page_text = bool(pt_items) and all(
            any(
                nd(c["doc_id"]) == target_doc and str(p) in (c.get("page_tok") or {}) and (len(et) < 6 or len(et & cw) / len(et) >= 0.50)
                for c, cw in zip(top_chunks, top_wtoks)
            )
            for p, et in pt_items
        )
        ctx_cov = eval_fb150_question_context(gq, top_chunks)

        std_hits = {k: bool(std_first_rank and std_first_rank <= k) for k in (1, 4, 6, 10, 20)}
        strict_hits = {k: bool(strict_first_rank and strict_first_rank <= k) for k in (1, 4, 6, 10, 20)}
        compl_k = bool(ev_pages) and (len(cov_k) == len(ev_pages))
        multi_mask.append(len(ev_pages) >= 2)

        rows.append({
            "id": gq["financebench_id"],
            "doc_name": gq["doc_name"],
            "question_type": gq.get("question_type"),
            "ev_pages": sorted(ev_pages),
            "n_ev_pages": len(ev_pages),
            "top_chunk_ids": [c["chunk_id"] for c in top_chunks],
            "top_chunk_pages": [c["source_pages"] for c in top_chunks],
            # Paper Metric (std)
            "std_first_rank": std_first_rank,
            "std_R1": std_hits[1],
            "std_R4": std_hits[4],
            "std_R6": std_hits[6],
            "std_R10": std_hits[10],
            "std_MRR": (1.0 / std_first_rank) if std_first_rank else 0.0,
            "std_MRR10": (1.0 / std_first_rank) if (std_first_rank and std_first_rank <= 10) else 0.0,
            "std_R4096tok": std_hit_4096,
            # Strict Metric
            "strict_first_rank": strict_first_rank,
            "strict_R1": strict_hits[1],
            "strict_R4": strict_hits[4],
            "strict_R6": strict_hits[6],
            "strict_R10": strict_hits[10],
            "strict_R20": strict_hits[20],
            "compl6": compl_k,
            "compl6_page_text": compl_page_text,
            "MRR10": (1.0 / strict_first_rank) if (strict_first_rank and strict_first_rank <= 10) else 0.0,
            "nDCG6": ndcg_k,
            "docHit6": doc_hit_k,
            # Diagnostics: paper vs strict delta
            "boundary_clipped_hit4": bool(std_hits[4] and not strict_hits[4]),
            "boundary_clipped_hit6": bool(std_hits[6] and not strict_hits[6]),
            "boundary_clipped_hit10": bool(std_hits[10] and not strict_hits[10]),
            "partial_multipage_hit6": bool(strict_hits[6] and not compl_k),
            # Context coverage & token budget
            "ctx_anypage_50": bool(ctx_cov["same_doc_anypage_50"]),
            "ctx_union_50": bool(ctx_cov["same_doc_union_50"]),
            "ctx_union_80": bool(ctx_cov["same_doc_union_80"]),
            "ctx_company_cov": bool(ctx_cov["same_company_anyfiling_cov"]),
            "ctx_tok4": int(sum(chunks[i]["token_count"] for i in order[:4])),
            "ctx_tok6": int(sum(chunks[i]["token_count"] for i in order[:6])),
            "ctx_tok10": int(sum(chunks[i]["token_count"] for i in order[:10])),
        })

    pct = lambda key: round(100.0 * float(np.mean([r[key] for r in rows])), 2)
    multi_rows = [r for r, m in zip(rows, multi_mask) if m]
    summary = {
        "questions": len(rows),
        "multi_page_questions": len(multi_rows),
        "paper_metric": {
            "std_R@1": pct("std_R1"),
            "std_R@4": pct("std_R4"),
            "std_R@6": pct("std_R6"),
            "std_R@10": pct("std_R10"),
            "std_MRR": round(float(np.mean([r["std_MRR"] for r in rows])), 4),
            "std_MRR@10": round(float(np.mean([r["std_MRR10"] for r in rows])), 4),
            "std_R@4096tok": pct("std_R4096tok"),
        },
        "strict_metric": {
            "strict_R@1": pct("strict_R1"),
            "strict_R@4": pct("strict_R4"),
            "strict_R@6": pct("strict_R6"),
            "strict_R@10": pct("strict_R10"),
            "strict_R@20": pct("strict_R20"),
            "compl@6": pct("compl6"),
            "compl@6_multi": round(100.0 * float(np.mean([r["compl6"] for r in multi_rows])), 2) if multi_rows else 0.0,
            "compl@6_page_text": pct("compl6_page_text"),
            "MRR@10": round(float(np.mean([r["MRR10"] for r in rows])), 4),
            "nDCG@6": round(float(np.mean([r["nDCG6"] for r in rows])), 4),
            "docHit@6": pct("docHit6"),
        },
        "context_metric": {
            "ctx_anypage_50": pct("ctx_anypage_50"),
            "ctx_union_50": pct("ctx_union_50"),
            "ctx_union_80": pct("ctx_union_80"),
            "ctx_company_cov": pct("ctx_company_cov"),
        },
        "paper_vs_strict_diagnostics": {
            "boundary_clipped_hits_k4": sum(1 for r in rows if r["boundary_clipped_hit4"]),
            "boundary_clipped_hits_k6": sum(1 for r in rows if r["boundary_clipped_hit6"]),
            "boundary_clipped_hits_k10": sum(1 for r in rows if r["boundary_clipped_hit10"]),
            "partial_multipage_hits_k6": sum(1 for r in rows if r["partial_multipage_hit6"]),
        },
        "budget": {
            "ctx_tok@4": round(float(np.mean([r["ctx_tok4"] for r in rows])), 1),
            "ctx_tok@6": round(float(np.mean([r["ctx_tok6"] for r in rows])), 1),
            "ctx_tok@10": round(float(np.mean([r["ctx_tok10"] for r in rows])), 1),
        },
    }
    return summary, rows


# --------------------------------------------------------------------------- Multi-Doc Gold v2 Evaluator

def gold_v2_evidence_items(q: Dict[str, Any], rule: str = "page") -> List[Tuple[str, int, Optional[Set[str]], bool]]:
    """[(doc_lower, page_1idx, distinctive_tokens_or_None, is_primary)].
    rule='page': evidence with <6 distinctive tokens only checks filing+page (main Gold v2 rule).
    rule='strict': always requires >=50% distinctive tokens on the evidence page.
    """
    out = []
    for e in q.get("evidence") or []:
        if "evidence_page_num" in e:
            et = wtoks(e.get("evidence_text") or "")
            out.append((
                nd(e["doc_name"]),
                int(e["evidence_page_num"]) + 1,
                et if et and (rule == "strict" or len(et) >= 6) else None,
                bool(e.get("is_primary", True)),
            ))
    return out


class GoldV2Store:
    def __init__(self, chunks: Sequence[Dict[str, Any]]):
        self.chunks = chunks
        self.docs = [nd(c["doc_id"]) for c in chunks]
        self.id_to_idx = {c["chunk_id"]: i for i, c in enumerate(chunks)}
        self._ct: Dict[int, Set[str]] = {}

    def item_hit(self, idx: int, item: Tuple[str, int, Optional[Set[str]], bool]) -> bool:
        d, p, et, _ = item
        if self.docs[idx] != d or str(p) not in self.chunks[idx]["page_tok"]:
            return False
        if et is None:
            return True
        if idx not in self._ct:
            self._ct[idx] = wtoks(self.chunks[idx]["text"])
        return len(et & self._ct[idx]) / len(et) >= 0.50

    def evaluate_items(self, items: Sequence[Tuple[str, int, Optional[Set[str]], bool]], chosen_idx: Sequence[int]) -> Dict[str, Any]:
        prim = [k for k, it in enumerate(items) if it[3]] or list(range(len(items)))
        cov_list = [any(self.item_hit(i, it) for i in chosen_idx) for it in items]
        cov_set = {k for k, ok in enumerate(cov_list) if ok}
        chosen_docs = {self.docs[i] for i in chosen_idx}
        by_doc: Dict[str, List[bool]] = defaultdict(list)
        for (doc, _, _, primary), ok in zip(items, cov_list):
            if primary:
                by_doc[doc].append(ok)
        return {
            "R": bool(cov_set),
            "comp": set(prim) <= cov_set,
            "fdh": {it[0] for it in items} <= chosen_docs,
            "any_doc": any(all(v) for v in by_doc.values()) if by_doc else False,
            "covered_flags": cov_list,
        }


def _slot_pattern(raw: str) -> re.Pattern:
    r = norm_text(raw)
    if any(c.isdigit() for c in r):
        core = r.strip(" ()$").replace("$", "").strip()
        return re.compile(r"(?<![\d.,])" + re.escape(core) + r"(?![\d]|[.,]\d)")
    return re.compile(r"(?<!\w)" + re.escape(r) + r"(?!\w)")


def _slot_matches_chunk(sl: Dict[str, Any], chunk_norm: str, chunk_wtoks: Set[str]) -> bool:
    if sl["pat"].search(chunk_norm):
        return True
    raw_wtoks = sl.get("raw_wtoks") or set()
    if len(raw_wtoks) >= 3:
        nums = sl.get("nums") or []
        if len(raw_wtoks & chunk_wtoks) >= max(2, int(0.6 * len(raw_wtoks))):
            if not nums or all(
                re.search(
                    r"(?<![\d.,])(?:" + re.escape(n) + (r"|" + re.escape(f"{int(n):,}") if n.isdigit() else "") + r")(?![\d])",
                    chunk_norm,
                )
                for n in nums
            ):
                return True
    return False


def _terms_of_must_include(item: str, required: Sequence[str]) -> Tuple[List[str], List[str]]:
    head, _, rest = item.partition(":")
    if not rest:
        return [item.strip()], list(required)
    year = re.search(r"\d{4}", head)
    key = re.sub(r"[^a-z0-9]", "", head.lower())
    files = [d for d in required if (year.group() in d if year else key in d.replace("_", ""))] or list(required)
    rest = rest.partition(":")[2] or rest
    return [t.strip() for t in rest.split(",") if t.strip()], files


def eval_gold_v2_question_context(
    q: Dict[str, Any],
    chosen_chunks: Sequence[Dict[str, Any]],
    doc_to_company: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    prim_evs = [e for e in (q.get("evidence") or []) if "evidence_page_num" in e and e.get("is_primary", True)]
    if not prim_evs:
        return {"scored": False}
    doc_to_company = doc_to_company or {}
    ch_docs = [nd(c["doc_id"]) for c in chosen_chunks]
    ch_comps = [norm_company(doc_to_company.get(d)) or doc_company(d) for d in ch_docs]
    ch_wtoks = [wtoks(c["text"]) for c in chosen_chunks]
    ch_norm = [norm_text(c["text"]) for c in chosen_chunks]

    prim_doc_anypage = []
    for e in prim_evs:
        d = nd(e["doc_name"])
        et = wtoks(e.get("evidence_text") or "")
        if not et:
            prim_doc_anypage.append(True)
            continue
        doc_u = set().union(*(ch_wtoks[i] for i, cd in enumerate(ch_docs) if cd == d)) if any(cd == d for cd in ch_docs) else set()
        prim_doc_anypage.append((et <= doc_u) if len(et) < 6 else (len(et & doc_u) / len(et) >= 0.50))

    required = [nd(d) for d in (q.get("required_docs") or q.get("workspace") or [])]
    ev_docs_by_slot: Dict[str, Set[str]] = {}
    for e in q.get("evidence") or []:
        if "evidence_page_num" in e and e.get("slot"):
            ev_docs_by_slot.setdefault(e["slot"], set()).add(nd(e["doc_name"]))
    spec = q.get("answer_spec") or {}
    listed = spec.get("answer_type") == "list" and spec.get("must_include")
    slots: List[Dict[str, Any]] = []
    text_slots: List[Tuple[str, List[str]]] = []
    for s in q.get("slots") or []:
        raw = str(s.get("raw_string") or "").strip()
        if not raw:
            continue
        files = sorted(ev_docs_by_slot.get(s.get("slot")) or required)
        entity = norm_company(s.get("entity") or "")
        anchors = {
            w for w in wtoks(f"{s.get('line_item') or ''} {s.get('what') or ''}")
            if not any(c.isdigit() for c in w) and w not in _GENERIC_SLOT_WORDS and norm_company(w) != entity
        }
        if listed and not any(c.isdigit() for c in raw):
            text_slots.append((raw, files))
            continue
        slots.append({
            "pat": _slot_pattern(raw), "files": files, "entity": entity, "anchors": anchors,
            "is_num": any(c.isdigit() for c in raw), "raw_wtoks": wtoks(raw), "nums": _extract_distinct_numbers(raw),
        })
    if listed:
        for k, item in enumerate(spec["must_include"]):
            terms, files = _terms_of_must_include(item, required)
            if any(c.isdigit() for t in terms for c in t):
                continue
            if terms and _COUNT_RE.match(terms[0]) and len(terms) == 1 and k < len(text_slots):
                terms, files = [text_slots[k][0]], text_slots[k][1]
            for t in terms:
                slots.append({"pat": _slot_pattern(t), "files": files, "entity": "", "anchors": set(), "is_num": False})

    slot_anypage, comp_anyfiling = [], []
    for sl in slots:
        files_set = set(sl["files"])
        hit_slot = any(_slot_matches_chunk(sl, ch_norm[i], ch_wtoks[i]) for i, cd in enumerate(ch_docs) if cd in files_set)
        slot_anypage.append(hit_slot)
        if hit_slot:
            comp_anyfiling.append(True)
            continue
        ent, anchors, ok_cross = sl["entity"], sl["anchors"], False
        if ent:
            for i, comp in enumerate(ch_comps):
                if comp == ent and _slot_matches_chunk(sl, ch_norm[i], ch_wtoks[i]):
                    if not sl["is_num"] or not anchors or bool(anchors & ch_wtoks[i]):
                        ok_cross = True
                        break
        comp_anyfiling.append(ok_cross)

    return {
        "scored": True,
        "primary_doc_anypage_compl": all(prim_doc_anypage),
        "slot_anypage_compl": all(slot_anypage) if slots else all(prim_doc_anypage),
        "company_anyfiling_compl": all(comp_anyfiling) if slots else all(prim_doc_anypage),
    }


def loss_stage(hit_ids: Set[str], pool: Set[str], head: Set[str], chosen: Set[str]) -> str:
    if hit_ids & chosen:
        return "chosen"
    if hit_ids & head:
        return "cut_by_selection"
    if hit_ids & pool:
        return "below_rerank_head"
    return "not_in_pool"


def eval_gold_v2_question(
    q: Dict[str, Any],
    store: GoldV2Store,
    chosen_ids: Sequence[str],
    lanes: Sequence[Dict[str, Any]],
    *,
    doc_to_company: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Evaluate a single Gold v2 question given chosen chunk IDs and lane diagnostics."""
    chosen_idx = [store.id_to_idx[cid] for cid in chosen_ids if cid in store.id_to_idx]
    chosen_set = set(chosen_ids)
    pool_set = {cid for lane in lanes for cid in lane.get("pre", [])}
    head_set = {cid for lane in lanes for cid in lane.get("head", [])}

    out: Dict[str, Any] = {
        "context_cov": eval_gold_v2_question_context(q, [store.chunks[i] for i in chosen_idx], doc_to_company=doc_to_company),
    }
    for rule in ("page", "strict"):
        items = gold_v2_evidence_items(q, rule)
        if not items:
            continue
        ev = store.evaluate_items(items, chosen_idx)
        item_stages = []
        for idx_it, (doc, page, et, primary) in enumerate(items):
            hits = {store.chunks[i]["chunk_id"] for i in range(len(store.chunks)) if store.item_hit(i, (doc, page, et, primary))}
            item_stages.append({
                "doc": doc,
                "page": page,
                "primary": primary,
                "covered": ev["covered_flags"][idx_it],
                "stage": loss_stage(hits, pool_set, head_set, chosen_set),
            })
        out[rule] = {
            "R": ev["R"],
            "comp": ev["comp"],
            "fdh": ev["fdh"],
            "any_doc": ev["any_doc"],
            "items": item_stages,
        }
    return out


def doc_routing(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Document level of the scored questions (rows with `docs_searched` / `docs_required`): full = every required document searched (evidence can
    only come from a searched document), exact = exactly the required ones, extra = searched but not required (each costs searches and rerank pairs).
    Same definitions as experiments/scripts/gold_v2/doc_routing_strategies.py."""
    scored = [r for r in rows if "page" in r and "docs_searched" in r]

    def _agg(sub):
        if not sub:
            return {"n": 0}
        S = [(set(r["docs_searched"]), set(r["docs_required"])) for r in sub]
        n = len(S)
        return {
            "n": n,
            "full_pct": round(100.0 * sum(R <= s for s, R in S) / n, 2),
            "exact_pct": round(100.0 * sum(s == R for s, R in S) / n, 2),
            "docs_mean": round(sum(len(s) for s, _ in S) / n, 2),
            "extra_docs_mean": round(sum(len(s - R) for s, R in S) / n, 2),
            "missing_cnt": sum(not R <= s for s, R in S),
        }

    return {"all": _agg(scored), "dev": _agg([r for r in scored if r["split"] == "dev"]), "test": _agg([r for r in scored if r["split"] == "test"])}


def summarize_gold_v2(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    scored = [r for r in rows if "page" in r]
    unscored = [r for r in rows if "page" not in r]
    dev = [r for r in scored if r["split"] == "dev"]
    test = [r for r in scored if r["split"] == "test"]

    def _agg(sub: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        if not sub:
            return {"n": 0}
        p = lambda fn: round(100.0 * sum(1 for r in sub if fn(r)) / len(sub), 2)
        return {
            "n": len(sub),
            "page_compl_pct": p(lambda r: r["page"]["comp"]),
            "page_compl_cnt": f"{sum(1 for r in sub if r['page']['comp'])}/{len(sub)}",
            "strict_compl_pct": p(lambda r: r["strict"]["comp"]),
            "page_R_pct": p(lambda r: r["page"]["R"]),
            "full_doc_hit_pct": p(lambda r: r["page"]["fdh"]),
            "ctx_doc_pct": p(lambda r: r["context_cov"]["primary_doc_anypage_compl"]),
            "ctx_slot_pct": p(lambda r: r["context_cov"]["slot_anypage_compl"]),
        }

    # Loss stages across all page evidence items
    stages = Counter(it["stage"] for r in scored for it in r["page"]["items"])
    tot_items = max(1, sum(stages.values()))
    loss_pct = {k: round(100.0 * stages.get(k, 0) / tot_items, 2) for k in ("chosen", "cut_by_selection", "below_rerank_head", "not_in_pool")}

    # Breakdown by structure & required_docs count
    by_struct = {}
    for st in sorted({r.get("structure", "unknown") for r in scored}):
        sub = [r for r in scored if r.get("structure", "unknown") == st]
        by_struct[st] = {
            "n": len(sub),
            "page_compl_pct": round(100.0 * sum(1 for r in sub if r["page"]["comp"]) / len(sub), 2),
        }

    return {
        "questions": len(rows),
        "scored": len(scored),
        "behavior_no_evidence": len(unscored),
        "all": _agg(scored),
        "dev": _agg(dev),
        "test": _agg(test),
        "loss_stage_pct": loss_pct,
        "loss_stage_counts": dict(stages),
        "by_structure": by_struct,
        **({"doc_routing": doc_routing(rows)} if any("docs_searched" in r for r in rows) else {}),
        "behavior_summary": {
            "n": len(unscored),
            "routing_counts": dict(Counter(r.get("routing", "unknown") for r in unscored)),
            "empty_plan_count": sum(1 for r in unscored if r.get("plan_len", -1) == 0),
        },
        "budget": {
            "mean_chunks": round(float(np.mean([r["n_chunks"] for r in rows])), 2),
            "mean_ctx_cl100k": int(round(float(np.mean([r["ctx_tokens_cl100k"] for r in rows])))),
            "asked_pairs_mean": round(float(np.mean([r.get("asked_pairs", 0) for r in rows])), 2),
            "asked_tokens_mean": int(round(float(np.mean([r.get("asked_tokens", 0) for r in rows])))),
        },
    }
