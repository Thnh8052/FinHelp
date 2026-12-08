"""Intermediate G3 steps for the gold v2 questions G3 misses (argv[1] = backend dir)."""
import json, os, sys
from pathlib import Path
os.environ.setdefault("SECRET_KEY", "eval-only-not-for-deployment")
B = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(B)); os.chdir(B)
exec(open(Path(sys.argv[0]).with_name("g3_compare.py"), encoding="utf-8").read().split("gold = [")[0].split("from app.modules.query_router.target_scope import ScopeDoc, decide_targets")[1].split("def sd")[0]) if False else None
from app.modules.query_router import catalog_route as CR, target_scope as TS
from app.modules.query_router.target_resolver import Filing, resolve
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
    return TS.ScopeDoc(d, lab, c, Filing(d, c.get("entity") or d, c.get("report_type") or "", c.get("fiscal_year"), c.get("fiscal_quarter"), c.get("comparable_year"), c.get("period_end")), list(c.get("years_covered") or []))
gold = {json.loads(l)["financebench_id"]: json.loads(l) for l in (EXP / "data/gold_review/multidoc_gold_200_v2_company_split.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
for qid in ["mdg_b02_009", "mdg_b15_012", "fb_expert_004", "mdg_b13_003", "mdg_b13_008", "mdg_b01_009", "mdg_b06_011"]:
    q = gold[qid]; ws = [nd(d) for d in q["workspace"]]; docs = [sd(d, cards.get(d, {})) for d in ws]
    named = TS._named(q["question"], docs)
    per = CR.clause_periods(q["question"], [d.card for d in docs]) if hasattr(CR, "clause_periods") else {}
    unc = [d.document_id for d in docs if CR.year_uncertain(d.card)] if hasattr(CR, "year_uncertain") else "n/a"
    t = TS.decide_targets(q["question"], docs, None, vi=False)
    print(f"\n{qid}: {q['question'][:150]}")
    print("  required:", sorted(nd(x) for x in q["required_docs"]))
    print("  named   :", [d.document_id for d in named], "| unlisted-name rule:", TS._lists_an_unmatched_name(q["question"], docs))
    print("  periods :", {ws[i]: (sorted(v[0]), v[1]) for i, v in per.items()})
    print("  uncertain-year docs:", unc)
    print("  G3 ->", t.document_ids, "| rule", t.rule, "| understood:", (t.understood or "")[:160])
