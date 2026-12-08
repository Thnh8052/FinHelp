# Quy trình đo đạc

> Viết tay ngày 04/12/2026. Hiện có phần **tìm kiếm (retrieval)**; phần câu trả lời của LLM (end-to-end) thêm vào mục 9 khi có kết quả.
> Định nghĩa chỉ số: `METRICS.md`. Code của từng bước: `CODE_MAP.md`. Bảng kết quả: `README.md`.

## 1. Câu hỏi mà quy trình trả lời

Mỗi thay đổi trong hệ thống (parser, cách chia đoạn, reranker, planner…) có làm **các trang chứa đáp án đến được tay LLM** thường xuyên hơn không, với chi phí bao nhiêu, và cải thiện đó có thật hay do may?

## 2. Dữ liệu

| Bộ | Dùng cho | Câu hỏi | Tài liệu |
|---|---|---|---|
| FinanceBench 150 (bản mở của bài FinanceBench) | Nhánh một báo cáo: câu hỏi kèm sẵn báo cáo cần đọc | 150 | `eval_84`: 84 PDF, 12.013 trang |
| Gold v2 (tự xây, đọc PDF để viết) | Nhánh nhiều báo cáo: hệ thống phải tự chọn báo cáo trong 50 PDF | 200 = 187 có trang bằng chứng + 13 câu kiểm hành vi (từ chối, hỏi lại) | `heldout_50`: 50 PDF, 7.689 trang |

Gold v2 chia theo công ty: dev 140 câu (công ty đã dùng khi chỉnh hệ thống), test 60 câu (9 công ty không dùng khi chỉnh). Chi tiết: `00_dataset_profile/DATASET_INTRODUCTION.md`; mã băm SHA-256 của mọi file dữ liệu ở cùng thư mục.

## 3. Các bước của một lần đo

```
PDF ──parse──> trang Markdown ──chia đoạn──> kho đoạn ──nhúng BGE-M3──> vector
                                                                        │
câu hỏi ──planner / câu hỏi con (DeepSeek, cache)──> các lượt tìm ──────┤
                                                                        ▼
                                 dense (+ BM25) ──> rerank Qwen3 ──> chọn đoạn theo ngân sách
                                                                        │
                                                                        ▼
                              các đoạn gửi cho LLM ──chấm với trang bằng chứng của gold──> PASS / FAIL từng câu
                                                                        │
                                                                        ▼
                                             tỉ lệ, chi phí, so sánh thống kê giữa các version
```

1. **Chuẩn bị kho đoạn** (một lần cho mỗi cấu hình): parse PDF, chia đoạn, nhúng. Kho và vector lưu trong `_data/` và `*/work/`.
2. **Khóa phần ngẫu nhiên vào cache** (một lần): kế hoạch planner và câu hỏi con do DeepSeek sinh, vector câu hỏi, điểm reranker. File trong `_shared/snapshots/`. Nhờ vậy mọi version dùng **cùng một** kế hoạch, và hai version chỉ khác đúng phần đang đo.
3. **Chạy version**: `<version>/run.py` dựng lại đúng cấu hình (`config.json`), chạy toàn bộ câu hỏi.
   - `--mode replay` (mặc định): chỉ đọc cache, không GPU, không API.
   - `--mode live`: gọi GPU / LLM thật, ghi thêm vào cache.
   - `--mode probe`: đếm cặp câu hỏi–đoạn chưa có điểm reranker, không gọi GPU.
4. **Chấm từng câu** bằng `_shared/metrics.py`: so các đoạn gửi đi với trang bằng chứng của gold. Kết quả từng câu ở `results/per_question*.jsonl`, tổng hợp ở `results/metrics.json`.
5. **So sánh hai version** trên cùng tập câu hỏi: bootstrap ghép cặp 95 % và kiểm định dấu (+sửa / −hỏng) (`03_probabilistic_audit/statistical_tests.py` → `results/significance_report.md`).

## 4. Hai cách tách đóng góp

- **Thang version** (v0 → v4): mỗi version là một mốc thật trong lịch sử dự án, có thể đổi nhiều thứ một lúc.
- **Các bậc một yếu tố** (`02_multi_doc/steps/`, 27 bậc): mỗi bậc chỉ đổi **một** yếu tố so với bậc trước, và chuỗi bậc đi đúng đến từng mốc version (kiểm từng đoạn). Thêm 8 lượt bỏ từng yếu tố khỏi v4 để đo đóng góp của nó trong hệ cuối.

## 5. Phần ngẫu nhiên của LLM

Planner và câu hỏi con do LLM sinh nên mỗi lần gọi một khác. Đo riêng: gọi độc lập 3 lần trên 30 câu mỗi nhánh, báo trung bình ± độ lệch và số câu cho cùng kết quả cả 3 lần (`03_probabilistic_audit/stability_3runs.py` → `results/stability_report.md`). 30 câu chọn ngẫu nhiên có seed cố định để xem tận mắt: `results/spotcheck_demo.html`.

## 6. Kiểm tra quy trình

| Kiểm tra | Cách làm | Kết quả gần nhất |
|---|---|---|
| Tái lập | `run_all_verify.py` chạy lại mọi version và mọi bậc ở chế độ replay, mọi số phải giữ nguyên | 04/12/2026 (sau khi sửa cách xếp hòa điểm RRF theo production): 9 version + độ ổn định + 27 bậc, lệch 0,00, 481 s (`verify.log`) |
| Chỉ số đúng | `_shared/audit_metrics.py` tính lại bằng code viết riêng; kiểm số trang của gold, độ đầy đủ của kho đoạn | 04/12/2026: khớp 100 % từng câu, không thấy lỗi (`METRICS.md` mục 6) |
| Test đơn vị | `_shared/test_shared.py` (chunker production ra đúng kho, thẻ R5 đúng production, luật chọn đoạn đúng production, nhánh một báo cáo ra đúng production, chỉ số, thống kê) | 04/12/2026: 11/11 đạt, gồm đối chiếu nhánh một báo cáo với production: 150/150 câu giống hệt (`CODE_MAP.md` mục 3) |
| GPU cho ra cùng vector | `verify_gpu_parity.py` | cosine 1,000000 |
| Cache không lệch đo thật | Bản cuối đo live 30 câu, so điểm reranker với cache | lệch lớn nhất 0,0078 |

## 7. Bằng chứng lưu lại sau mỗi lần chạy

- `results/run.log`: commit, chế độ, cấu hình, cài đặt hiệu lực, từng file đầu vào (kích thước, sha256), dùng cache ra sao, **mỗi câu một dòng** (báo cáo đã tìm / cần tìm, số đoạn, token, PASS / FAIL, trang bằng chứng mất ở bước nào), tóm tắt, thời gian.
- `results/run_manifest.json`: commit, phiên bản thư viện, mã băm dữ liệu vào.
- `02_multi_doc/score_trace/<version>/score_trace.html`: từng đoạn của từng câu, điểm ở mỗi bước và luật nào loại nó.

## 8. Giới hạn đã biết

- Chỉ đo tìm kiếm; LLM có thể vẫn trả lời sai khi đủ trang, hoặc đúng khi thiếu (mục 9 sẽ đo).
- Mọi version dùng cùng một bộ kế hoạch planner; chưa đo các đời prompt planner cũ.
- Thời gian chỉ đo live ở bản cuối mỗi nhánh.
- Một báo cáo: bước L3 → v2/R0 gộp hai thay đổi (sửa parser + st1024).
- Một báo cáo: code tìm kiếm viết lại trong `versions/`; có test chứng minh ra đúng production 150/150 câu (`CODE_MAP.md` mục 3).
- FinanceBench dùng luật 30 % tỉ lệ token; với kho đoạn nhỏ của baseline luật này dễ dãi (`METRICS.md` mục 6).

## 9. Đo câu trả lời của LLM (end-to-end)

Đã chạy 7 lượt FinanceBench (3 lượt mốc + 4 ô parser × cách chia đoạn), chưa chấm. Kế hoạch: `04_end_to_end/PLAN_E2E_2026-12-03.md`. Cập nhật mục này khi có kết quả.

- Script: `04_end_to_end/e2e.py`. Mỗi câu đi qua đúng code production: luật đầu vào → luật chọn báo cáo → `generate_answer` (prompt `SYSTEM_V5`, DeepSeek, cài đặt production) → kiểm tra đầu ra bằng code (`policy.clean`, `review.run_checks`). Chỉ thay phần các đoạn gửi cho mô hình.
- Ba chế độ: `dry` dựng prompt, đếm token, ước tiền, không gọi gì; `live` chỉ hỏi câu chưa có câu trả lời và **bắt buộc có trần tiền** (`--max-usd`); `replay` chỉ đọc `answers.jsonl` và chạy lại phần kiểm tra trên chữ đã lưu.
- Mỗi câu trả lời lưu kèm mã băm của đúng yêu cầu đã gửi (prompt, các đoạn, ghi chú, mô hình); code đổi làm yêu cầu khác đi thì script dừng, không dùng nhầm câu trả lời cũ.
- 10 câu chạy thử chọn ngẫu nhiên với seed cố định, chung cho mọi lượt.
- Test: `04_end_to_end/test_e2e.py` 15/15, `04_end_to_end/test_stores_2x2.py` 5/5 (04/12/2026).
- Bảng parser × cách chia đoạn: 3 kho mới dựng bằng `04_end_to_end/stores_2x2.py` (nhúng và chấm reranker trên GPU), tìm kiếm bằng đúng đường production một báo cáo, 600 câu trả lời; số ở `04_end_to_end/PLAN_E2E_2026-12-03.md` mục 7 bước 3. Tổng tiền end-to-end đến nay ≈ 2,47 USD.
- Đã chạy đủ 150 câu (04/12/2026): kiến thức sẵn có (`own_knowledge`, prompt riêng), trang bằng chứng PyMuPDF, trang bằng chứng Markdown; 0 lỗi, ≈ 0,64 USD kể cả chạy thử; số liệu ở `04_end_to_end/PLAN_E2E_2026-12-03.md` mục 7. Chưa chấm đúng / sai.
- Mỗi lượt chạy thật giữ `live_<giờ>.log` và `live_<giờ>_manifest.json`; replay ghi `replay.log`.
