# FinAnalyst-AI — đánh giá retrieval qua các version (`versions/`)

> *File này do `versions/build_reports.py` sinh; không sửa tay.* Mỗi version là một thư mục riêng: `config.json`, `run.py`, `results/metrics.json`, `results/per_question*.jsonl` (kết quả từng câu), `results/run_manifest.json` (commit, gói, mã băm dữ liệu vào).

## 1. Dữ liệu

- **134 PDF** (19,702 trang, 234.34 MB): `eval_84` (84 PDF, 12,013 trang) cho nhánh một tài liệu, `heldout_50` (50 PDF, 7,689 trang) cho nhánh nhiều tài liệu.
- **350 câu hỏi**: 150 FinanceBench (một tài liệu) + 200 Gold v2 (nhiều tài liệu; 140 dev / 60 test chia theo công ty; 187 câu chấm bằng chứng + 13 câu hành vi).
- Chi tiết: [00_dataset_profile/DATASET_INTRODUCTION.md](00_dataset_profile/DATASET_INTRODUCTION.md).

## 2. Lịch sử version (kết quả chính)

**Nhánh 1 — một tài liệu** (FinanceBench, kho `single`; `strict R@6` / `compl@6`):

| Version | Thay đổi | Kết quả |
| :--- | :--- | ---: |
| v0 / BL1 | Cách của bài FinanceBench (PyMuPDF, 1024 ký tự, bge-base) | 62.00% / 48.67% |
| v1 / L3 | Docling + trượt 1024/128 + BGE-M3 | 58.00% / 49.33% |
| v2 / R0 | Docling đã sửa + chia theo trang st1024 | 62.00% / 50.67% |
| v2 / R1 | + Qwen3 reranker | 80.00% / 74.00% |
| v2 / R3f | + câu hỏi con DeepSeek | 92.00% / 87.33% |
| **v3 / R3f** | + kho Chandra (sửa trang scan / bảng hỏng) — **bản cuối** | 91.33% / 86.67% |

**Nhánh 2 — nhiều tài liệu** (Gold v2, 187 câu; `page_compl`):

| Version | Thay đổi | Kết quả |
| :--- | :--- | ---: |
| v0a | Kho chung, chỉ dense, không planner (6 đoạn) | 17.11% (32/187) |
| v0b | Kho chung, dense + Qwen3, không planner | 33.16% (62/187) |
| v1 | Planner + tìm kiếm đời đầu (dense, trộn RRF 8, cứng 6 đoạn) | 40.64% (76/187) |
| v2 | Q13af: BM25, Qwen 15, làn câu hỏi, R5, ngân sách 10+ đoạn / 8k, rel 0,5 | 74.33% (139/187) |
| v3 | TK-49: rel 0,2, 13k token cl100k, làn câu hỏi từng báo cáo, cửa sổ rerank | 89.84% (168/187) |
| **v4 = production** | winrank K = 10 + kho Chandra (production `d555b0c`) | 90.37% (169/187) |

`v4` **trùng production** `d555b0c` (G3 chỉ gợi ý, planner + R5 bổ sung). Đóng góp **từng yếu tố** của mỗi bước: [02_multi_doc/README.md](02_multi_doc/README.md) mục 3.

## 3. Quy trình chạy và chấm

1. **Chạy**: mỗi `run.py` dựng lại đúng cấu hình của version (cài đặt production trong `backend/app/core/config.py`, code tìm kiếm production `hybrid_search.py`, `catalog_route.r5`), chạy trên toàn bộ câu hỏi, ghi kết quả từng câu.
2. **Cache (chạy lại không cần GPU/API)**: kế hoạch planner và câu hỏi con (DeepSeek), vector câu hỏi (BGE-M3), điểm reranker (Qwen3) được khóa trong `_shared/snapshots/`. `--mode replay` (mặc định) chỉ đọc cache → số **khớp 0,00**; `--mode live` gọi GPU/LLM thật và có thể lưu thêm vào cache.
3. **Chấm** (`_shared/metrics.py`, so với trang bằng chứng của gold):
   - `std R@k` / `strict R@k`: có ít nhất 1 trang bằng chứng trong k đoạn đầu (strict: trang chiếm ≥ 30 % token của đoạn).
   - `compl@6` / `page_compl`: **đủ mọi** trang bằng chứng trong các đoạn gửi cho mô hình (điều kiện để tính được đáp án).
   - `ctx_slot`: mỗi số/khái niệm gold cần đều xuất hiện trong các đoạn (không phụ thuộc số trang).
   - Mức tài liệu: *đủ / khít / thừa* báo cáo so với `required_docs`; độ bền khi kế hoạch sai (k3/k4/k5).
   - Chi phí: số đoạn, token cl100k gửi đi, cặp rerank; thời gian live chỉ ở bản cuối.
4. **So sánh**: bootstrap ghép cặp 95 % CI (10.000 lần, seed 20261130) + kiểm định dấu chính xác (+sửa/−hỏng) — [significance_report.md](03_probabilistic_audit/results/significance_report.md).
5. **Xác suất của LLM**: planner/câu hỏi con gọi 3 lần độc lập trên 30 câu — [stability_report.md](03_probabilistic_audit/results/stability_report.md); 30 câu chọn ngẫu nhiên để xem tận mắt — [spotcheck_demo.html](03_probabilistic_audit/results/spotcheck_demo.html).
6. **Kiểm tái lập**: `run_all_verify.py` chạy lại mọi version và mọi bậc ở chế độ replay, mọi số cũ phải giữ nguyên.
7. **Log chi tiết** (mỗi lần chạy ghi đè):
   - `<version>/results/run.log`: commit, chế độ chạy, cấu hình, cài đặt hiệu lực, từng file đầu vào (kích thước, sha256, số dòng), dùng cache (tra từ cache / chấm trên GPU / còn thiếu), **mỗi câu một dòng** (báo cáo đã tìm và cần tìm, số đoạn, token, cặp rerank, PASS/FAIL, trang bằng chứng mất ở bước nào; nhiều tài liệu: kế hoạch planner và báo cáo R5 thêm), log nội bộ của backend, tóm tắt, thời gian.
   - `02_multi_doc/steps/results/steps_run.log`: mỗi bậc một dòng (Δ so với bậc trước, +sửa/−hỏng, thời gian); chi tiết ở `<bậc>/run.log`.
   - `verify.log`: lệnh, mã thoát, thời gian, PASS/FAIL của từng version; khi lệch thì liệt kê từng chỉ số `cũ -> mới`.
8. **Vết điểm từng chunk** (`02_multi_doc/score_trace.py --version <v2|v3|v4>`): mỗi câu, mỗi báo cáo, mỗi chunk các lượt tìm đã xem: hạng ở bước tìm đầu, cosine, điểm Qwen, tỉ lệ so với điểm cao nhất của lượt tìm, có chứa trang bằng chứng không, và **luật đầu tiên làm nó rơi** (ngoài phần reranker xem / rel / làn câu hỏi giữ 3 / trần số đoạn / ngân sách token). Quyết định tính lại khớp production ở mọi câu. Trang xem: `02_multi_doc/score_trace/<version>/score_trace.html`.

## 4. Độ ổn định qua 3 lượt LLM

- Một tài liệu `v3/R3f` (`compl@6`, 30 câu): **88.89% ± 1.57%**, cùng kết quả cả 3 lượt: 26/30.
- Nhiều tài liệu `v4` (`page_compl`, 30 câu test): **84.44% ± 1.57%**, cùng kết quả cả 3 lượt: 28/30.

## 5. Chưa đo (nêu rõ trong báo cáo)

- **Chất lượng câu trả lời và hành vi** (chấm đáp án, từ chối đúng): thư mục này chỉ đo retrieval; bộ 100–200 câu hành vi làm sau.
- **Các đời prompt planner**: mọi version dùng cùng một bộ kế hoạch; đo đời prompt cũ cần gọi lại DeepSeek (~0,2 USD mỗi đời).
- **Thời gian của các bản cũ**: chỉ bản cuối của mỗi nhánh được đo live.
- **Một tài liệu, bước `L3 → v2/R0`** gộp sửa parser + cắt st1024 (cần nhúng lại một kho mới để tách).

## 6. Lệnh (từ `FinAnalyst-AI_production/`)

```powershell
$py = 'backend\.venv\Scripts\python.exe'
# Chạy lại toàn bộ từ cache, 0 GPU / 0 API (khoảng 20-30 phút)
& $py versions/run_all_verify.py
# Thống kê, demo 30 câu, báo cáo
& $py versions/03_probabilistic_audit/statistical_tests.py
& $py versions/03_probabilistic_audit/spotcheck_sample.py
& $py versions/build_reports.py
# Một version / các bậc một yếu tố
& $py versions/02_multi_doc/v4_winrank10_chandra/run.py --mode replay
& $py versions/02_multi_doc/steps/run_steps.py --mode replay
# Đếm cặp rerank còn thiếu (0 GPU), rồi chấm chúng trên GPU
& $py versions/02_multi_doc/steps/run_steps.py --mode probe
& $py versions/02_multi_doc/steps/run_steps.py --mode live --url <REMOTE_GPU_URL>
```
