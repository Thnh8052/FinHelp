"""VT-12b: the questions any arm got wrong, asked again with the ambiguity removed (owner 08/12: the FinanceBench questions are synthetic and may be
unclear). Each rewrite only says what the gold justification assumed (period mapping, line item, metric definition); it never states the answer.
Same 6 excerpts, arms ON and TOOL, results/answers_clear.json. Pfizer 02419 (spin-off of Upjohn) is not asked again: the gold is wrong, Upjohn was
separated in 2020, and any rewrite that leads to "yes" would be leading the model.
"""
import asyncio
import json
import sys

import run

REWRITES = {
    "financebench_id_02608": "Using the income statement, what is Best Buy's FY2015 - FY2017 3 year average net profit margin (as a %)? Define net profit "
                             "margin as net earnings attributable to Best Buy Co., Inc. shareholders divided by revenue, for each year, then average the "
                             "three margins. Answer in units of percents and round to one decimal place.",
    "financebench_id_00283": "Pfizer has incurred most of the total costs it expects for the separation of Upjohn. In USD million, how much of the expected "
                             "total separation cost is still to be incurred in the future?",
    "financebench_id_00299": "Among all of JPM's segments shown in its 2021 Q1 segment results, including Corporate, which segment had the lowest net revenue?",
    "financebench_id_00605": "In this question FY2023 means the 12 months ended January 28, 2023 (which Ulta Beauty calls fiscal 2022), and Q4 of FY2023 is "
                             "the last quarter of that period. What percent of Ulta Beauty's total spend on stock repurchases for FY2023 occurred in Q4 of FY2023?",
    "financebench_id_00606": "In this question FY2023 means the 12 months ended January 28, 2023 (which Ulta Beauty calls fiscal 2022), and wages expense means "
                             "store payroll and benefits. Did Ulta Beauty's wages expense as a percent of net sales increase or decrease in FY2023?",
    "financebench_id_00651": "Compare Johnson & Johnson's expected FY2023 growth in adjusted operational EPS (excluding currency, at the mid-point of guidance) "
                             "with its FY2022 adjusted EPS growth. Is the growth expected to accelerate in FY2023?",
    "financebench_id_01902": "Which Best Buy product category performed the best in the domestic (USA) market during Q2 of FY2024, measured by comparable "
                             "sales growth?",
    "financebench_id_01911": "What was MGM's FY2022 interest coverage ratio? Use Adjusted EBIT as the numerator, derived from the Adjusted EBITDAR "
                             "reconciliation by removing depreciation and amortization and rent expense, and annual interest expense as the denominator. "
                             "If Adjusted EBIT is negative, say what that means for the ratio.",
}


async def main():
    sys.stdout.reconfigure(encoding="utf-8")
    picked = {r["id"]: (r, g) for r, g in run.select_questions() + run.select_questions("hard")}
    settings, generator, llm_client, calculations = run.setup_backend()
    by_id = {c["chunk_id"]: c for c in run.load_audit_chunks("st1024_chandra", "eval_84")}
    out = []
    for i, (qid, question) in enumerate(REWRITES.items()):
        row, g = picked[qid]
        chunks = run.context_chunks(row, by_id)
        item = {"id": qid, "original_question": g["question"], "question": question, "gold_answer": g["answer"]}
        for arm in (("on", "tool") if i % 2 == 0 else ("tool", "on")):
            item[arm] = await run.one(arm, settings, generator, llm_client, calculations, question, chunks)
        out.append(item)
        print(f"  {i + 1}/{len(REWRITES)} {qid} on {item['on']['sec']}s tool {item['tool']['sec']}s", flush=True)
    await llm_client.close()
    (run.RES / "answers_clear.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("usd", round(sum(x[a]["usd_peak"] for x in out for a in ("on", "tool")), 4))


if __name__ == "__main__":
    asyncio.run(main())
