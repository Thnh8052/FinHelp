# Bản đồ code: mỗi bước nằm ở file nào

> Viết tay ngày 04/12/2026. Đường dẫn tính từ `FinAnalyst-AI_production/`. Số dòng đúng tại commit `d555b0c` (production hiện tại, `main` = `1f353f4` chỉ thêm merge).
> Mở đúng bản đã chạy: mỗi `results/run_manifest.json` ghi commit; xem file ở commit đó bằng `git show <commit>:<đường dẫn>`.

## 1. Ba loại code và mức bằng chứng

| Loại | Nghĩa | Bằng chứng code đã thật sự chạy |
|---|---|---|
| **Production, import thẳng** | Script trong `versions/` gọi đúng hàm của `backend/` | Commit ghi trong `run_manifest.json`; chạy lại ra đúng số (`verify.log`) |
| **Production, có test đối chiếu** | Kho dữ liệu được tạo trước bằng code production, có test chứng minh tạo lại ra y hệt | Test trong `versions/_shared/test_shared.py` |
| **Viết trong `versions/`** | Code của chính thư mục này (baseline bài báo, chỉ số, thống kê, nhánh một báo cáo) | File nằm ngay trong `versions/`; chạy lại ra đúng số |

## 2. Từ PDF đến kho đoạn

| Bước | Dùng ở version | Code | Loại |
|---|---|---|---|
| Đọc PDF bằng PyMuPDF | `01_single_doc/v0` (baseline bài báo) | `versions/01_single_doc/_single_common.py:151` `parse_pymupdf_eval84` | Viết trong `versions/` |
| Cắt 1.024 ký tự, chồng 30 (cách của bài FinanceBench) | v0 BL1 | `_single_common.py:85` `recursive_char_split`, `:184` `build_lc1024_chunks` | Viết trong `versions/` |
| Cắt cố định 256 token | v0 BL2, v1 L1 | `_single_common.py:211` `build_fixed_tok_chunks` | Viết trong `versions/` |
| Cắt trượt 1024/128 token BGE-M3 | v1 L2, L3 | `_single_common.py:251` `build_sliding_bge_chunks` | Viết trong `versions/` |
| Đọc PDF bằng Docling | v1 trở đi | `backend/app/modules/ingestion/parser.py:45` `_docling_pages`, `:63` `DoclingSession` | Production; đầu ra đã lưu ở `versions/_data/outputs/parsing/1_docling_raw/` (commit `9bab31e`) |
| Sửa lỗi sau Docling (bảng, tiêu đề, chú thích…) | v2 trở đi | `backend/app/modules/ingestion/postprocess/run.py` và các file cùng thư mục (`table_regrid.py`, `headings.py`, …) | Production; đầu ra ở `versions/_data/outputs/parsing_report/audit_b5_2026-11-25/pp/` |
| Đọc lại trang scan / bảng hỏng bằng Chandra | v3 một báo cáo, v4 nhiều báo cáo | `backend/app/modules/ingestion/api_readers.py:146` `read_chandra` | Production, API trả phí; chỉ giữ đầu ra (kho `st1024_chandra`) |
| **Cắt theo cấu trúc st1024** | v2 trở đi | `backend/app/modules/ingestion/chunker.py:183` `FinancialChunkerService.chunk_document` | Production, **có test đối chiếu**: `versions/_shared/test_shared.py:206-240` chạy chunker production trên 6 báo cáo, ra đúng từng đoạn đã lưu |
| Nhúng BGE-M3 | v1 L1b, L3 trở đi | GPU worker `kaggle_gpu_worker.ipynb`, gọi qua `versions/_shared/gpu_client.py` | Có kiểm: `versions/verify_gpu_parity.py` (cosine 1,000000 so với vector đã lưu) |

## 3. Tìm kiếm

### Nhánh nhiều báo cáo (`02_multi_doc`, v0–v4) — production, import thẳng

Điều phối chung: `versions/02_multi_doc/_multi_common.py:270` `_run_multidoc` (thay Qdrant / MongoDB bằng kho trong bộ nhớ `InMemoryIndex` `:84`, `InMemoryChunkRepo` `:104`, và điểm reranker đọc từ cache `SnapshotReranker` `:179`).

| Bước | Code production |
|---|---|
| Planner chọn báo cáo + câu hỏi con | `backend/app/modules/query_router/planner.py:181` `plan_multi_doc` (kết quả lấy từ cache `_shared/snapshots/gold_v2_plans.json`, tạo bởi `_shared/generate_llm_snapshots.py`) |
| Nối kế hoạch vào phạm vi báo cáo | `planner.py:96` `expand_plan` |
| R5: báo cáo được gọi tên trong câu hỏi | `backend/app/modules/query_router/catalog_route.py:490` `r5`; thẻ báo cáo `backend/app/modules/chat/scope.py:44` `catalog_card` (test `test_r5_cards_are_the_production_cards`) |
| Tìm kiếm theo kế hoạch: dense + BM25, rerank Qwen3, luật chọn đoạn, ngân sách token | `backend/app/modules/retrieval/hybrid_search.py:237` `retrieve_planned`; BM25 `:80`; luật chọn `:130` `allocate_planned`; trần theo số báo cáo `:104` `planned_ceilings` (test `test_cut_reasons_follow_the_production_allocation`) |
| Trộn thứ hạng | `backend/app/modules/retrieval/fusion.py:7` `rrf_merge`, `:42` `fuse_with_rerank` |
| Cài đặt (rel, trần token, K cửa sổ…) | `backend/app/core/config.py` (mỗi version ghi đè vài cài đặt trong `config.json` của nó) |

### Nhánh một báo cáo (`01_single_doc`, v2–v3) — viết trong `versions/`

| Bước | Code |
|---|---|
| Dense trên đúng báo cáo | `versions/01_single_doc/_single_common.py:346` `dense_retrieve_orders` |
| Câu hỏi + câu hỏi con trộn RRF (2 : 1) | `_single_common.py:377` `rrf_orders_weighted` (câu hỏi con từ cache `fb150_subqueries.json`, sinh bởi `backend/app/modules/query_router/decomposer.py:33`) |
| Rerank Qwen3 và trộn | `_single_common.py:453` `rerank_fb150_stage` |
| Điều phối R0 … R3f | `_single_common.py:558` `_run_st1024` |

**Test đối chiếu với production** (04/12/2026): `versions/_shared/test_shared.py::test_single_doc_ladder_equals_production_retrieve_research` chạy đúng hàm một báo cáo của production `backend/app/modules/retrieval/hybrid_search.py` `retrieve_research` (dense RRF [câu hỏi × 2, 3 câu hỏi con × 1] → 20 đoạn → trộn Qwen3 → 6 đoạn) với cùng dữ liệu cache, so với `v3_chandra_final` R3f: **150/150 câu giống hệt 6 đoạn và thứ tự**.
Lần chạy đầu ra 149/150: câu `financebench_id_01902` có hai đoạn điểm RRF bằng nhau tuyệt đối; `versions/` khi đó xếp theo số thứ tự đoạn, production theo thứ tự gặp trước (`fusion.py:7` `rrf_merge`). Đã sửa `versions/` theo production ngày 04/12/2026 (`_single_common.py` `rrf_orders_weighted`). Số đổi sau khi sửa: chỉ `R@1`, `MRR@10`, `nDCG@6` của R2, R3f (chữ số thứ 3–4, ví dụ v3 R3f `MRR@10` 0,6632 → 0,6620) và vài số token trung bình; `compl@6`, `strict R@k` không đổi (`verify.log` 04/12).

## 4. Chấm, thống kê, báo cáo

| Bước | Code |
|---|---|
| Các chỉ số | `versions/_shared/metrics.py` (định nghĩa và số dòng: `versions/METRICS.md`) |
| Kiểm tra độc lập các chỉ số | `versions/_shared/audit_metrics.py` → `versions/_shared/results/audit_metrics.log` |
| Bootstrap, kiểm định dấu | `versions/_shared/stats.py` |
| Các bậc một yếu tố | `versions/02_multi_doc/steps/run_steps.py` |
| Vết điểm từng đoạn | `versions/02_multi_doc/score_trace.py` |
| Độ ổn định 3 lượt LLM | `versions/03_probabilistic_audit/stability_3runs.py` |
| Bảng thống kê / demo 30 câu | `versions/03_probabilistic_audit/statistical_tests.py`, `spotcheck_sample.py` |
| Chạy lại mọi version, so số cũ | `versions/run_all_verify.py` → `versions/verify.log` |
| Sinh README | `versions/build_reports.py` |
| Log mỗi lần chạy | `versions/_shared/runlog.py`; manifest `versions/_shared/manifest.py` |
| Câu trả lời end-to-end (luật đầu vào → chọn báo cáo → `generate_answer` → kiểm tra đầu ra, đều là code production import thẳng) | `versions/04_end_to_end/e2e.py`; production `backend/app/modules/generation/generator.py` `generate_answer`, `llm_client.py` `chat_completion`, `answer_check/review.py` `run_checks`; test `versions/04_end_to_end/test_e2e.py` |

## 5. Chỗ còn hở

- Đầu ra parser (Docling, sửa lỗi, Chandra) không có test tạo lại. Chủ dự án quyết định không cần (04/12).
