"""Audit Gold v2 (200 questions) against the source PDFs, with no model calls.

For every question:
  - each evidence snippet: found on its page (evidence_page_num is 0-based), on a neighbouring page, elsewhere in the
    document, or nowhere;
  - each slot value: printed on a page of that slot's evidence (any scale: 1,234 / 1.234 / (1,234)), elsewhere, or nowhere;
  - the stored reasoning program, re-executed, gives the answer_spec values.

usage: <python with pymupdf> -I gold_audit.py <gold.jsonl> <pdf_dir> <out.jsonl>
"""
import json, math, re, sys

_norm = lambda s: re.sub(r"[^a-z0-9$%.]+", "", str(s).lower())


def snippet_found(snippet, page, w=40):
    """True when >= 80 % of 40-char probes of the normalised snippet occur in the normalised page."""
    n, body = _norm(snippet), _norm(page)
    if not n:
        return False
    if len(n) <= w:
        return n in body
    step = max((len(n) - w) // 7, 1)
    pr = [n[i:i + w] for i in range(0, len(n) - w + 1, step)][:8]
    return sum(p in body for p in pr) >= 0.8 * len(pr)


def _digits(x):
    """Significant digits of a number, without sign, separators, leading zeros or trailing zeros after the point."""
    s = f"{abs(float(x)):.6f}".rstrip("0").rstrip(".")
    return s.replace(".", "").lstrip("0")


def _page_numbers(page):
    out = set()
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", page):
        tok = m.group(0).replace(",", "")
        try:
            out.add(_digits(tok))
        except ValueError:
            pass
    return out


def value_on_page(value, raw, page):
    """The value's significant digits (any scale or sign), or its raw string, occur on the page."""
    if raw and _norm(raw) and _norm(raw) in _norm(page):
        return True
    try:
        d = _digits(value)
    except (TypeError, ValueError):
        return False
    return bool(d) and d in _page_numbers(page)


def run_program(src):
    env = {}
    exec(src, env)
    return env["calculate"]()


def values_match(out, spec_values, rel=0.005, absol=0.011):
    """Keys of spec_values whose program output is missing or differs beyond tolerance."""
    bad = []
    for k, v in spec_values.items():
        o = out.get(k) if isinstance(out, dict) else None
        if isinstance(v, (int, float)) and isinstance(o, (int, float)):
            if not math.isclose(o, v, rel_tol=rel, abs_tol=absol):
                bad.append(k)
        elif o != v:
            bad.append(k)
    return bad


if __name__ == "__main__":
    import pymupdf
    gold_path, pdf_dir, out_path = sys.argv[1:4]
    cache = {}

    def pages(doc):
        if doc not in cache:
            cache[doc] = [p.get_text() for p in pymupdf.open(f"{pdf_dir}/{doc}.pdf")]
        return cache[doc]

    out = []
    for line in open(gold_path, encoding="utf-8"):
        r = json.loads(line)
        res = {"id": r["financebench_id"], "split": r["provenance"]["split"] if "split" in r["provenance"] else "",
               "behavior": r["behavior"], "evidence": [], "slots": [], "program": None}
        ev_pages = {}
        for e in r.get("evidence") or []:
            P, i = pages(e["doc_name"]), e["evidence_page_num"]
            if 0 <= i < len(P) and snippet_found(e["evidence_text"], P[i]):
                where = "page"
            elif any(0 <= j < len(P) and snippet_found(e["evidence_text"], P[j]) for j in (i - 1, i + 1)):
                where = "neighbour"
            else:
                hit = [j for j, p in enumerate(P) if snippet_found(e["evidence_text"], p)]
                where = f"elsewhere:{hit[:3]}" if hit else "missing"
            res["evidence"].append({"doc": e["doc_name"], "page": i, "slot": e.get("slot"), "where": where,
                                    "text": e["evidence_text"][:160]})
            ev_pages.setdefault(e.get("slot"), []).append((e["doc_name"], i))
        for s in r.get("slots") or []:
            if not isinstance(s.get("value"), (int, float)):
                continue
            locs = ev_pages.get(s["slot"], [])
            near = [pages(d)[j] for d, i in locs for j in (i - 1, i, i + 1) if 0 <= j < len(pages(d))]
            if any(value_on_page(s["value"], s.get("raw_string"), p) for p in near):
                where = "evidence_page"
            else:
                docs = {d for d, _ in locs} or set(r.get("required_docs") or [])
                where = "elsewhere" if any(value_on_page(s["value"], s.get("raw_string"), p) for d in docs for p in pages(d)) else "missing"
            res["slots"].append({"slot": s["slot"], "what": s.get("what"), "value": s["value"], "raw": s.get("raw_string"), "where": where})
        prog = (r.get("reasoning") or {}).get("program")
        spec = (r.get("answer_spec") or {}).get("values") or {}
        if prog:
            try:
                res["program"] = {"bad_keys": values_match(run_program(prog), spec)}
            except Exception as ex:  # a broken program is a finding, not a crash
                res["program"] = {"error": repr(ex)[:200]}
        out.append(res)
    with open(out_path, "w", encoding="utf-8") as f:
        for x in out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(len(out), "questions audited ->", out_path)
