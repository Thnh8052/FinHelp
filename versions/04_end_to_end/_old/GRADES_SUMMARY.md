# Kết quả chấm E2E (subagent, đủ 7/7 lượt × 150 câu)

| Lượt | Số câu chấm | Đúng | Tỷ lệ | Grounded=yes | Lỗi chính |
|---|---|---|---|---|---|
| own_knowledge | 150 | 80 | 53.3% | N/A (closed-book) | wrong_number_or_calc: 39, wrong_conclusion_or_fact: 20, retrieval_miss_refusal: 7, incomplete_answer: 4 |
| evidence_pages_pymupdf | 150 | 146 | 97.3% | 150 | wrong_conclusion_or_fact: 2, retrieval_miss_refusal: 1, wrong_number_or_calc: 1 |
| evidence_pages_markdown | 150 | 146 | 97.3% | 150 | wrong_number_or_calc: 2, incomplete_answer: 1, wrong_conclusion_or_fact: 1 |
| pymupdf_sliding | 150 | 139 | 92.7% | 149 | retrieval_miss_refusal: 7, wrong_conclusion_or_fact: 3, incomplete_answer: 1 |
| pymupdf_structure | 150 | 140 | 93.3% | 150 | retrieval_miss_refusal: 8, wrong_conclusion_or_fact: 2 |
| production_parser_sliding | 150 | 127 | 84.7% | 150 | retrieval_miss_refusal: 16, wrong_conclusion_or_fact: 4, wrong_number_or_calc: 3 |
| production_single_doc | 150 | 140 | 93.3% | 150 | retrieval_miss_refusal: 7, wrong_conclusion_or_fact: 3 |
