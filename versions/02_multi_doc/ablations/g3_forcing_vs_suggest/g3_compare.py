"""G3 (decide_targets) and R5 at a given backend checkout, document level on gold v2 (no plans needed). argv[1] = backend dir."""
import json, os, sys
from pathlib import Path
os.environ.setdefault("SECRET_KEY", "eval-only-not-for-deployment")
B = Path(sys.argv[1]); sys.path.insert(0, str(B)); os.chdir(B)
from app.modules.query_router.catalog_route import r5
from app.modules.query_router.target_resolver import Filing
from app.modules.query_router.target_scope import ScopeDoc, decide_targets
EXP = Path(__file__).resolve().parents[3] / "_data"  # versions/_data (was an absolute experiments/ path)
nd = lambda v: str(v or "").lower().replace("-", "_").strip()
cards = {}
for p in (EXP / "outputs/cache/multi_doc_planner/catalog_heldout50.jsonl", EXP / "outputs/cache/multi_doc_planner/catalog_vlm3.jsonl"):
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        row = json.loads(line); meta = row.get("vlm_meta") or row.get("text_meta") or row.get("meta") or {}
        pe, fy = meta.get("period_end") or "", meta.get("fiscal_year")
        cards[nd(row["doc"])] = {"entity": meta.get("company_name") or "", "aliases": list(meta.get("aliases") or []), "ticker": meta.get("ticker"),
            "period": f"FY{pe[:4]}" if len(pe) >= 4 and pe[:4].isdigit() else (f"FY{fy}" if fy else ""), "period_end": pe, "fiscal_year": fy,
            "fiscal_quarter": meta.get("fiscal_quarter"), "comparable_year": meta.get("comparable_year"), "report_type": meta.get("report_type") or "",
            "years_covered": list(meta.get("years_covered") or [])}
def sd(d, c):
    lab = " | ".join(x for x in (c.get("entity"), c.get("report_type"), f"FY{c.get('fiscal_year')}" if c.get("fiscal_year") else "") if x) or d
    return ScopeDoc(d, lab, c, Filing(d, c.get("entity") or d, c.get("report_type") or "", c.get("fiscal_year"), c.get("fiscal_quarter"), c.get("comparable_year"), c.get("period_end")), list(c.get("years_covered") or []))
gold = [json.loads(l) for l in (EXP / "data/gold_review/multidoc_gold_200_v2_company_split.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
res = {}
for q in gold:
    if not q.get("required_docs"): continue
    ws = [nd(d) for d in q["workspace"]]; R = {nd(d) for d in q["required_docs"]}
    G = set(decide_targets(q["question"], [sd(d, cards.get(d, {})) for d in ws], None, vi=False).document_ids)
    N = set(r5(q["question"], ws, {d: cards.get(d, {}) for d in ws}) or [])
    res[q["financebench_id"]] = {"g3": sorted(G), "r5": sorted(N), "req": sorted(R)}
resolved = [k for k, v in res.items() if v["g3"]]
miss = [k for k in resolved if not set(res[k]["req"]) <= set(res[k]["g3"])]
print(f"G3 resolves {len(resolved)}/187, misses a required doc in {len(miss)}: {miss}")
json.dump(res, open(sys.argv[2], "w"), indent=0)
