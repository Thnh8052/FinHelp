# Các chỉ số đo: định nghĩa, code, kiểm tra

> Viết tay ngày 04/12/2026, không do `build_reports.py` sinh. Mọi dòng code dẫn tới `versions/_shared/metrics.py` (gọi tắt `metrics.py`) và `versions/_shared/stats.py`.
> Mục 1-6: tìm kiếm (retrieval). Mục 7: câu trả lời cuối (thêm 10/12/2026). Mục 8: chỉ số nào là chuẩn phổ biến, chỉ số nào dự án tự đặt.

## 1. Thế nào là thành công (chủ dự án chốt 04/12/2026)

Một câu hỏi tài chính chỉ trả lời đúng được khi **mọi con số cần dùng nằm trong các đoạn gửi cho LLM**. Thiếu một trang, LLM phải đoán hoặc từ chối. Vì vậy:

| Mức | Thành công nghĩa là | Chỉ số chính | Bản cuối hiện tại |
|---|---|---|---|
| Một câu hỏi, phần tìm kiếm | Mọi trang bằng chứng của gold nằm trong các đoạn gửi cho LLM | một báo cáo: `compl@6`; nhiều báo cáo: `page_compl` | 86,67 % (FinanceBench) / 90,37 % (Gold v2) |
| Một câu hỏi, chọn báo cáo | Đã tìm trong đủ mọi báo cáo cần (không thì bằng chứng không thể có) | `doc full` | 99,47 % (Gold v2) |
| Cả hệ thống, chi phí | Không mua độ đúng bằng cách nhồi ngữ cảnh | token gửi đi, số đoạn, cặp rerank, thời gian | 10.646 token, 14,4 đoạn, 129 cặp, 8,9 s trung vị / 13,5 s p90 (Gold v2) |
| Câu hỏi, câu trả lời | Câu trả lời đúng theo gold (judge, sai số 2 %) | độ chính xác end-to-end | 82,0 % (FinanceBench) / 90,5 % (Gold v2) |

Ba chỉ số **đặt lên đầu báo cáo**: `compl@6`, `page_compl`, chi phí. Các chỉ số còn lại để giải thích vì sao đạt hoặc trượt.

**Không đặt ngưỡng số cố định** (kết quả đã có trước khi định nghĩa, đặt ngưỡng lúc này là chọn sau khi xem). Thành công được đánh giá so với các mốc:

1. Bản cuối hơn baseline của bài báo **có ý nghĩa thống kê** (kiểm định dấu, p < 0,05) ở cả hai nhánh.
2. Luôn báo **khoảng cách dev / test** của Gold v2.
3. Chi phí nằm trong trần của production (13.000 token cl100k mỗi câu nhiều báo cáo, 6 đoạn mỗi câu một báo cáo) và báo thời gian p90.

Chú ý khi trình bày `page_compl`: tập dev (129 câu, công ty đã dùng khi chỉnh hệ thống) 93,02 %, tập test (58 câu, 9 công ty chưa từng dùng) **84,48 %**. Con số trung thực về khả năng tổng quát là con số trên test.

## 2. Hai cách xác định "đoạn có chứa trang bằng chứng"

Đây là nền của mọi chỉ số bên dưới. Gold ghi bằng chứng dạng (báo cáo, số trang, đoạn văn bằng chứng). Số trang trong gold đếm từ 0, trang trong kho đoạn đếm từ 1, nên code luôn dùng `evidence_page_num + 1` (đã kiểm, mục 6).

| Tên | Một đoạn được tính là chứa trang bằng chứng p khi | Dùng ở | Code |
|---|---|---|---|
| **Luật tỉ lệ 30 %** (strict) | Đoạn thuộc đúng báo cáo **và** trang p chiếm ≥ 30 % số token của đoạn | FinanceBench: `strict R@k`, `compl@6`, `MRR@10`, `nDCG@6` | `strict_hit_pages`, `metrics.py:80` |
| **Luật trang + chữ** (page) | Đoạn thuộc đúng báo cáo, có chữ của trang p, **và** chứa ≥ 50 % từ đặc trưng của đoạn văn bằng chứng. Nếu đoạn văn bằng chứng có dưới 6 từ đặc trưng thì chỉ cần đúng trang | Gold v2: `page_compl`, `page_R` | `gold_v2_evidence_items` `metrics.py:337`, `GoldV2Store.item_hit` `metrics.py:362` |

"Từ đặc trưng" (`wtoks`, `metrics.py:29`): từ có chứa chữ số, hoặc dài từ 5 ký tự, viết thường. Ví dụ "Net sales were $280,522 million" cho {`sales`, `$280`, `522`, `million`}.

Vì sao FinanceBench dùng luật 30 %: để không tính may cho một đoạn dài vắt qua nhiều trang chỉ dính vài dòng của trang bằng chứng. Với kho st1024 (mỗi đoạn chỉ thuộc một trang) luật 30 % trùng với "đúng trang". **Giới hạn đã kiểm (mục 6C):** với kho đoạn nhỏ (BL1 1.024 ký tự) luật này dễ dãi: đoạn đúng trang nhưng không chứa phần bằng chứng vẫn được tính. Hướng sai lệch này làm baseline của bài báo trông **tốt hơn** thực tế, tức làm phần cải tiến của dự án trông nhỏ đi, không phóng đại.

## 3. Nhánh một báo cáo (FinanceBench 150) — `eval_fb150_rankings`, `metrics.py:174`

Đầu vào: thứ tự các đoạn mà hệ thống trả về cho từng câu hỏi. k là số đoạn đầu được xét; production gửi 6 đoạn (`RETRIEVAL_TOP_K = 6`).

| Chỉ số | Đo gì | Cách tính | Code |
|---|---|---|---|
| `std R@k` (chỉ số của bài báo) | Có ít nhất một đoạn "trúng" trong k đoạn đầu | "Trúng" = đúng báo cáo và (trùng một trang bằng chứng **hoặc** chứa nguyên văn 30–60 ký tự đầu của đoạn bằng chứng) | `is_paper_std_hit` `:55`, dùng ở `:193-204`, `:238` |
| `std R@4096tok` | Như trên, nhưng giới hạn theo tổng 4.096 token thay vì số đoạn | Cộng dồn token các đoạn theo thứ tự | `:202-204` |
| `strict R@k` | Có ít nhất một trang bằng chứng trong k đoạn đầu, theo luật 30 % | Hạng đầu tiên một trang bằng chứng xuất hiện ≤ k | `:206-217`, `:239` |
| **`compl@6`** (chính) | **Đủ mọi** trang bằng chứng trong 6 đoạn đầu | Tập trang bằng chứng ⊆ tập trang đã phủ trong 6 đoạn | `:218`, `:240` |
| `compl@6_multi` | `compl@6` chỉ trên 35 câu có từ 2 trang bằng chứng | | `:308` |
| `compl@6_page_text` (thêm 04/12) | Như `compl@6` nhưng dùng **luật trang + chữ** của Gold v2: mỗi đoạn văn bằng chứng cần một đoạn đúng trang chứa ≥ 50 % từ đặc trưng của nó | Cột phụ, để hai nhánh dùng chung một cách hiểu và để so cách chia đoạn ở end-to-end | `:225-235`, `:309` |
| `MRR@10` | Trang bằng chứng đầu tiên đứng cao đến đâu | 1 / hạng đầu tiên nếu ≤ 10, không thì 0; lấy trung bình | `:269` |
| `nDCG@6` | Thứ tự 6 đoạn đầu tốt đến đâu khi có nhiều trang bằng chứng | Mỗi hạng đem lại 1 nếu có trang bằng chứng **mới**; chia cho mức lý tưởng | `:219-221` |
| `docHit@6` | Có ít nhất một đoạn thuộc đúng báo cáo trong 6 đoạn đầu | | `:224` |
| `ctx_union_50` | Các đoạn cùng báo cáo trong 6 đoạn đầu, gộp lại, có chứa ≥ 50 % từ đặc trưng của mọi đoạn bằng chứng không (không xét số trang) | Gộp từ đặc trưng; ngưỡng 100 % nếu đoạn bằng chứng dưới 6 từ | `eval_fb150_question_context` `:122`, `:148-153` |
| `ctx_anypage_50`, `ctx_union_80`, `ctx_company_cov` | Biến thể: một đoạn duy nhất ≥ 50 %; gộp ≥ 80 %; chấp nhận báo cáo khác của cùng công ty | | `:149-163` |
| `boundary_clipped_hit@k` | Bài báo tính trúng nhưng luật 30 % không tính (đoạn chỉ dính mép trang) | | `:273-275` |
| `ctx_tok@k` | Tổng token của k đoạn đầu (chi phí) | Token BGE-M3 | `:282-284` |

## 4. Nhánh nhiều báo cáo (Gold v2, 187 câu có bằng chứng + 13 câu hành vi)

Đầu vào: **toàn bộ các đoạn production gửi cho LLM** (không cắt ở k cố định; trần 13.000 token cl100k, `MULTIDOC_PLANNED_MAX_TOKENS`).

| Chỉ số | Đo gì | Cách tính | Code |
|---|---|---|---|
| **`page_compl`** (chính) | Mọi bằng chứng **chính** (`is_primary`) đều có trong các đoạn gửi đi | Luật trang + chữ; tất cả mục chính phải được phủ | `evaluate_items` `:372-383`, gộp ở `summarize_gold_v2` `:599` |
| `strict_compl` | Như trên nhưng luôn đòi ≥ 50 % từ đặc trưng, kể cả đoạn bằng chứng ngắn | | `:340`, `:601` |
| `page_R` | Có ít nhất một bằng chứng (kể cả phụ) | | `:382` |
| `full_doc_hit` | Mọi báo cáo có bằng chứng đều có đoạn trong ngữ cảnh | | `:384` |
| `ctx_slot` | Mọi con số / khái niệm gold cần (các "slot") đều xuất hiện trong ngữ cảnh, ở đúng báo cáo, không xét số trang | So khớp chuỗi số có ranh giới, hoặc ≥ 60 % từ của slot cùng các số | `eval_gold_v2_question_context` `:427-509` |
| `ctx_doc` | Mọi bằng chứng chính có đủ chữ ở bất kỳ trang nào của đúng báo cáo | | `:441-449` |
| `doc full / exact / extra` | Mức báo cáo: đã tìm trong đủ báo cáo cần / đúng bằng chúng / số báo cáo thừa | So `docs_searched` với `required_docs` | `doc_routing` `:564-584` |
| Giai đoạn mất bằng chứng | Một bằng chứng bị mất ở đâu: không có trong kết quả tìm ban đầu / có nhưng reranker không đưa lên / đưa lên nhưng bị luật chọn loại / được chọn | | `loss_stage` `:512-519` |
| Chi phí | Số đoạn, token cl100k gửi đi, số cặp câu hỏi–đoạn đưa cho reranker, thời gian | | `:638-643` |

Tách dev / test: theo công ty (`provenance.split`), báo riêng từng tập.

## 5. So sánh hai version — `stats.py`

| Phép tính | Đo gì | Code |
|---|---|---|
| Bootstrap ghép cặp 95 % | Khoảng tin cậy của chênh lệch (điểm phần trăm), lấy mẫu lại 10.000 lần trên cùng các câu hỏi, seed 20261130 | `paired_bootstrap_ci` `stats.py:10` |
| Kiểm định dấu chính xác | Chỉ đếm câu đổi kết quả: +sửa (cũ trượt, mới đạt), −hỏng (ngược lại). p là xác suất ra lệch như vậy nếu hai bản ngang nhau (tương đương kiểm định McNemar chính xác) | `exact_sign_test` `stats.py:31` |
| Ghép hai lượt chạy | Bắt buộc cùng tập câu hỏi, trả về cả danh sách câu sửa / hỏng | `compare_binary_runs` `stats.py:48` |

Giới hạn: báo cáo có nhiều phép so sánh nhưng không hiệu chỉnh cho so sánh nhiều lần. Các bước chính có p < 0,001 nên không đổi kết luận; các bước p gần 0,05 cần đọc thận trọng.

## 6. Kiểm tra các chỉ số (04/12/2026)

Script viết riêng, không gọi `metrics.py` cho phần tính: `versions/_shared/audit_metrics.py`. Log: `versions/_shared/results/audit_metrics.log`. Bộ test `versions/_shared/test_shared.py` (04/12): **11/11 đạt**, gồm test đối chiếu nhánh một báo cáo với production (150/150 câu giống hệt sau khi sửa cách xếp hai điểm RRF bằng nhau theo production, `CODE_MAP.md` mục 3).

| Kiểm tra | Kết quả |
|---|---|
| **A. Số trang của gold khớp trang thật** (đoạn văn bằng chứng phải nằm ở trang `evidence_page_num + 1`) | FinanceBench: 188/188 đúng (1 mục quá ngắn để xét), cả Docling lẫn PyMuPDF. Gold v2: 684/684 đúng; 6 mục có chữ y hệt ở một trang khác nữa (Boeing p.19/21, MGM p.70/72), trang gold vẫn đúng. 96 mục quá ngắn để xét |
| **B. Kho đoạn đầy đủ thông tin trang** | 8 kho, 0 đoạn thiếu bảng token theo trang, 0 lệch giữa danh sách trang và bảng token, 0 trùng mã đoạn. st1024: 0 % đoạn vắt qua nhiều trang; cắt trượt 1024/128: 89,3 % |
| **C. Tính lại `compl@6` bằng code riêng** (6 cấu hình FinanceBench) | Khớp 100 % từng câu với kết quả đã lưu |
| **D. Tính lại `page_compl` bằng code riêng** (v0a, v3, v4) | 32/187, 168/187, 169/187: khớp 100 % từng câu |
| **E. Dữ liệu gold** | FinanceBench: 0 mục bằng chứng thiếu chữ, 35 câu có ≥ 2 trang. Gold v2: 780 mục (641 chính), mọi báo cáo của bằng chứng chính đều nằm trong `required_docs` |

**So sánh các luật xác định "chứa trang bằng chứng"** (FinanceBench, `compl@6`, %):

| Cấu hình | Luật 30 % (đang dùng) | Chỉ cần đúng trang | Trang + chữ (như Gold v2) | Chỉ cần chữ |
|---|---|---|---|---|
| BL1 bài báo (PyMuPDF, 1.024 ký tự) | 48,7 | 48,7 | **33,3** | 36,0 |
| BL2 (PyMuPDF, 256 token) | 46,0 | 50,7 | **22,0** | 25,3 |
| L3 (Docling thô, cắt trượt 1024/128) | 49,3 | 60,7 | 46,7 | 54,7 |
| v2 R0 (st1024) | 50,7 | 50,7 | 49,3 | 54,7 |
| v2 R3f | 87,3 | 87,3 | 86,7 | 92,0 |
| **v3 R3f (bản cuối)** | 86,7 | 86,7 | 86,0 | 91,3 |

Đọc bảng:
- Với hệ thống cuối, các luật chênh nhau dưới 1 điểm: con số 86,7 % vững.
- Với kho đoạn nhỏ của baseline, luật 30 % tính may cho đoạn đúng trang mà thiếu phần bằng chứng (BL1 48,7 so với 33,3). Phần cải tiến thật của dự án còn **lớn hơn** con số đang báo.
- "Chỉ cần đúng trang" thưởng cho đoạn dài vắt nhiều trang (L3 60,7), nên không dùng làm chỉ số chính.
- Luật 30 % chỉ bỏ sót 4 câu có đủ chữ bằng chứng (đều ở L3, đoạn vắt trang).

**Không tìm thấy lỗi tính toán nào trong `metrics.py`.**

## 7. Câu trả lời cuối (end-to-end) — `04_end_to_end/judge.py`, `summarize.py`

| Chỉ số | Đo gì | Cách tính | Code |
|---|---|---|---|
| **Độ chính xác** (chính) | Câu trả lời khớp đáp án gold | Judge `gpt-6-luna` (reasoning low, JSON) gán một trong ba nhãn đúng / sai / không trả lời; số cách đáp án ≤ 2 % vẫn tính đúng; số trung gian mà câu hỏi không hỏi không quyết định nhãn | `judge.py` (`PROMPT`, `judge_one`) |
| Tỉ lệ sai / không trả lời | Hai loại thất bại tách riêng: nói sai nguy hiểm hơn từ chối | Đếm nhãn | `summarize.py` `run_stats` |
| Nguyên nhân (`cause`) | Vì sao sai: khác định nghĩa, sai số, kết luận sai, thiếu một phần, sai công ty / kỳ, không trả lời | Judge ghi thêm một trường; **không bao giờ đổi nhãn** | `judge.py` `CAUSES` |
| Chấm bằng máy (đối chiếu) | Kiểm judge bằng luật cố định trên Gold v2 (có `answer_spec`) | So số với dung sai; liệt kê câu judge và máy lệch nhau | `backend/evals/grading.py`, `judge.py` `machine_grade` |
| Độ ổn định câu trả lời | Cùng đoạn trích, gọi bước viết 3 lần trên mẫu 30 + 30 | Trung bình ± độ lệch chuẩn số câu đúng; số câu cùng nhãn cả 3 lượt; danh sách câu đổi nhãn | `summarize.py` `stability` |
| Dev / test | Khoảng cách trên công ty đã dùng khi chỉnh và công ty chưa thấy (Gold v2) | Tách theo `provenance.split` | `summarize.py` `by_split` |
| Chi phí, độ trễ | USD bước trả lời và judge; giây p50 / p90 / p95 | Cộng `cost_usd`; thời gian từ log | `summarize.py`, `05_latency/` |

## 8. Chỉ số phổ biến và chỉ số dự án tự đặt

**Phổ biến** (dùng trong bài FinanceBench và các bài RAG / tìm kiếm thông tin):

| Chỉ số | Ghi chú |
|---|---|
| `std R@k`, `std R@4096tok` | Recall@k đúng cách của bài FinanceBench (trúng trang hoặc trích nguyên văn); dùng để so với bài báo |
| `strict R@k`, `page_R` | Vẫn là Recall@k / page hit, chỉ đổi luật "trúng" chặt hơn |
| `docHit@6` | Hit rate mức tài liệu |
| `MRR@10`, `nDCG@6` | Chỉ số xếp hạng chuẩn |
| Độ chính xác câu trả lời bằng LLM-as-judge (đúng / sai / không trả lời) | Cách chấm của FinanceBench và đa số bài RAG |
| Token gửi đi, độ trễ p50 / p90 | Chi phí và tốc độ |
| Bootstrap ghép cặp 95 %, kiểm định dấu chính xác (McNemar) | So sánh hai hệ thống trên cùng câu hỏi |

**Dự án tự đặt** (vì Recall@k chỉ cần một trang trúng, trong khi câu hỏi tài chính thiếu một con số là sai):

| Chỉ số | Thấy thêm được gì |
|---|---|
| `compl@6`, `page_compl`, `compl@6_multi` | Đủ **mọi** trang bằng chứng: điều kiện cần để tính đúng đáp án |
| Luật trang + chữ, `strict_compl`, `compl@6_page_text` | Đúng trang chưa đủ, đoạn phải chứa chữ của bằng chứng; chống tính may với đoạn dài |
| `boundary_clipped_hit@k` | Đo mức bài báo tính may cho đoạn chỉ dính mép trang |
| `ctx_slot`, `ctx_doc`, `ctx_union_50` (và biến thể) | Có đủ con số cần dùng không, bất kể số trang |
| `doc full / exact / extra`, độ bền k3 / k4 / k5 | Lỗi nằm ở bước chọn báo cáo hay bước tìm trong báo cáo; hệ thống chịu được kế hoạch sai đến đâu |
| Giai đoạn mất bằng chứng (`loss_stage`), vết điểm từng chunk | Bằng chứng rơi ở bước nào: tìm ban đầu, reranker, luật chọn |
| Cặp rerank, số đoạn | Chi phí GPU; kiểm không mua độ đúng bằng cách nhồi ngữ cảnh |
| Nguyên nhân sai (`cause`), chấm máy đối chiếu | Phân biệt lỗi thật với lệch định nghĩa; kiểm chính judge |
| Độ ổn định 3 lượt (tìm kiếm và câu trả lời), khoảng cách dev / test | Bao nhiêu phần chênh lệch là nhiễu của LLM; kết quả có tổng quát sang công ty mới không |
