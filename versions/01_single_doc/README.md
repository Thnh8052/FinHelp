# Nhánh 1 — Một tài liệu (FinanceBench 150 câu / 84 PDF)

> *File này do `versions/build_reports.py` sinh từ `results/metrics.json`; không sửa tay.*

**Hai cách chấm** (cùng một kết quả tìm kiếm):
- **Paper (`std`)**: trúng khi đúng file PDF và chunk giao bất kỳ trang bằng chứng nào — để so thẳng với FinanceBench (Islam et al., 2023) và ChunkingPaper (Jimeno Yepes et al., 2024).
- **Strict**: một trang chỉ tính trúng khi chiếm **≥ 30 % token** của chunk; `compl@6` đòi **đủ mọi trang** bằng chứng trong 6 chunk đầu.
- **Trang + chữ** (cùng luật Gold v2): mỗi đoạn văn bằng chứng phải có một chunk đúng trang chứa ≥ 50 % từ đặc trưng của nó (đoạn bằng chứng dưới 6 từ: chỉ cần đúng trang). Định nghĩa đủ: `versions/METRICS.md`.

## 1. Kho `single` (đã chọn đúng 1 báo cáo, như người dùng thật)

| Version / bước | Chunks | `std R@4` | `std R@6` | `std R@10` | `std R@4k tok` | `strict R@6` | `compl@6` | `compl@6` trang + chữ | `compl@6` nhiều trang | `MRR@10` | `nDCG@6` | `ctxU50` | Cắt mép @6 | Token @6 | Cặp rerank/câu |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v0 / BL1: PyMuPDF + 1024 ký tự + bge-base *(cách của FinanceBench)* | 47,607 | 54.67% | 62.00% | 74.00% | 82.00% | **62.00%** | **48.67%** | 33.33% | 17.14% | 0.4311 | 0.4316 | 51.33% | 0 | 1,317 | — |
| v0 / BL2: PyMuPDF + 256 token + bge-base *(cách của ChunkingPaper)* | 38,082 | 51.33% | 60.67% | 70.67% | 78.00% | **54.00%** | **46.00%** | 22.00% | 25.71% | 0.3604 | 0.3694 | 44.00% | 10 | 1,416 | — |
| v1 / L1: Docling thô + 256 token + bge-base | 41,307 | 50.00% | 63.33% | 76.00% | 80.67% | **57.33%** | **47.33%** | 16.67% | 25.71% | 0.3565 | 0.3668 | 31.33% | 9 | 1,580 | — |
| v1 / L1b: Docling thô + 256 token + BGE-M3 | 41,307 | 50.00% | 58.67% | 70.00% | 76.00% | **54.67%** | **43.33%** | 20.67% | 11.43% | 0.3269 | 0.3381 | 33.33% | 6 | 1,568 | — |
| v1 / L2: Docling thô + trượt 1024/128 + bge-base *(bị cắt 512 token)* | 11,783 | 52.00% | 61.33% | 72.67% | 52.00% | **49.33%** | **38.67%** | 38.00% | 11.43% | 0.2962 | 0.3017 | 74.67% | 18 | 6,071 | — |
| v1 / L3: Docling thô + trượt 1024/128 + BGE-M3 | 11,783 | 58.67% | 66.00% | 76.67% | 58.67% | **58.00%** | **49.33%** | 46.67% | 22.86% | 0.3661 | 0.3850 | 74.00% | 12 | 6,065 | — |
| v2 / R0: Docling đã sửa + st1024 + BGE-M3 (dense) | 16,157 | 54.67% | 62.00% | 72.67% | 58.00% | **62.00%** | **50.67%** | 49.33% | 28.57% | 0.4133 | 0.4274 | 71.33% | 0 | 4,437 | — |
| v2 / R1: + Qwen3 reranker (thứ tự thuần) | 16,157 | 74.00% | 80.00% | 84.00% | 76.00% | **80.00%** | **74.00%** | 72.67% | 62.86% | 0.5849 | 0.6161 | 86.00% | 0 | 4,511 | 19.39 |
| v2 / R1f: + Qwen3 reranker (trộn RRF) | 16,157 | 67.33% | 74.00% | 82.00% | 70.67% | **74.00%** | **63.33%** | 62.00% | 40.00% | 0.5236 | 0.5416 | 80.67% | 0 | 4,504 | 19.39 |
| v2 / R2: + câu hỏi con DeepSeek (RRF 2:1) | 16,157 | 76.67% | 86.00% | 91.33% | 81.33% | **86.00%** | **73.33%** | 72.00% | 42.86% | 0.5734 | 0.6016 | 87.33% | 0 | 4,538 | — |
| v2 / R3: câu hỏi con + Qwen3 (thứ tự thuần) | 16,157 | 84.00% | 90.00% | 94.67% | 87.33% | **90.00%** | **86.67%** | 85.33% | 77.14% | 0.6810 | 0.7186 | 96.67% | 0 | 4,548 | 19.39 |
| v2 / R3f: câu hỏi con + Qwen3 (trộn RRF) | 16,157 | 86.67% | 92.00% | 95.33% | 87.33% | **92.00%** | **87.33%** | 86.67% | 77.14% | 0.6616 | 0.7092 | 96.00% | 0 | 4,564 | 19.39 |
| v3 / R0: kho Chandra + st1024 (dense) | 16,201 | 54.67% | 61.33% | 72.00% | 58.00% | **61.33%** | **50.00%** | 48.67% | 28.57% | 0.4178 | 0.4286 | 71.33% | 0 | 4,439 | — |
| v3 / R1f: + Qwen3 reranker (trộn RRF) | 16,201 | 67.33% | 73.33% | 82.00% | 70.00% | **73.33%** | **62.67%** | 61.33% | 40.00% | 0.5261 | 0.5413 | 80.00% | 0 | 4,508 | 19.39 |
| v3 / R2: + câu hỏi con DeepSeek | 16,201 | 76.00% | 85.33% | 91.33% | 81.33% | **85.33%** | **72.67%** | 71.33% | 42.86% | 0.5687 | 0.5957 | 87.33% | 0 | 4,533 | — |
| **v3 / R3f (BẢN CUỐI): Chandra + câu hỏi con + Qwen3** | 16,201 | 87.33% | 91.33% | 95.33% | 88.00% | **91.33%** | **86.67%** | 86.00% | 77.14% | 0.6620 | 0.7071 | 95.33% | 0 | 4,567 | 19.39 |

## 2. Kho `shared` (tìm chung 84 PDF, chưa chọn báo cáo)

| Version / bước | `std R@6` | `std R@10` | `strict R@6` | `compl@6` | `ctxU50` |
| :--- | ---: | ---: | ---: | ---: | ---: |
| v0 / BL1: PyMuPDF + 1024 ký tự + bge-base *(cách của FinanceBench)* | 40.00% | 47.33% | 39.33% | 30.00% | 25.33% |
| v0 / BL2: PyMuPDF + 256 token + bge-base *(cách của ChunkingPaper)* | 37.33% | 46.00% | 33.33% | 26.00% | 21.33% |
| v1 / L1: Docling thô + 256 token + bge-base | 34.67% | 45.33% | 30.00% | 22.67% | 14.67% |
| v1 / L1b: Docling thô + 256 token + BGE-M3 | 41.33% | 50.00% | 38.00% | 31.33% | 19.33% |
| v1 / L2: Docling thô + trượt 1024/128 + bge-base *(bị cắt 512 token)* | 32.00% | 44.67% | 23.33% | 16.00% | 35.33% |
| v1 / L3: Docling thô + trượt 1024/128 + BGE-M3 | 50.67% | 62.00% | 43.33% | 34.67% | 50.00% |
| v2 / R0: Docling đã sửa + st1024 + BGE-M3 (dense) | 50.00% | 56.67% | 48.67% | 36.67% | 53.33% |
| v2 / R1: + Qwen3 reranker (thứ tự thuần) | 63.33% | 67.33% | 63.33% | 52.67% | 68.00% |
| v2 / R1f: + Qwen3 reranker (trộn RRF) | 59.33% | 65.33% | 58.67% | 48.00% | 63.33% |
| v2 / R2: + câu hỏi con DeepSeek (RRF 2:1) | 35.33% | 44.00% | 35.33% | 24.67% | 31.33% |
| v2 / R3: câu hỏi con + Qwen3 (thứ tự thuần) | 53.33% | 57.33% | 53.33% | 44.00% | 54.00% |
| v2 / R3f: câu hỏi con + Qwen3 (trộn RRF) | 52.00% | 57.33% | 52.00% | 40.67% | 51.33% |
| v3 / R0: kho Chandra + st1024 (dense) | 50.67% | 56.67% | 49.33% | 36.67% | 53.33% |
| v3 / R1f: + Qwen3 reranker (trộn RRF) | 59.33% | 66.00% | 58.67% | 48.00% | 64.00% |
| v3 / R2: + câu hỏi con DeepSeek | 34.67% | 44.00% | 34.67% | 24.67% | 30.67% |
| **v3 / R3f (BẢN CUỐI): Chandra + câu hỏi con + Qwen3** | 51.33% | 56.00% | 51.33% | 40.00% | 50.67% |

## 3. Thời gian (chỉ đo ở bản cuối)

- `v3 / R3f`, 30 câu chạy live không cache: reranker trung bình **2.566 s**, trung vị 2.52 s, p90 2.938 s; điểm live lệch điểm cache tối đa 0.009381.
- Các bản cũ không đo thời gian (cần GPU chạy lại từng bản; không ảnh hưởng số chất lượng).

## 4. Vì sao Paper và Strict lệch nhau

1. **Cắt mép trang** (cột *Cắt mép @6*): chunk trượt qua 2 trang mang vài dòng cuối trang *p* vẫn được Paper tính trúng trang *p* dù không chứa bảng cần; Strict (≥ 30 % token) loại các trúng giả này.
2. **Trúng 1 trang và đủ mọi trang**: `R@k` chỉ cần 1 trang; `compl@6` đòi đủ để mô hình tính được (câu cần 2+ trang).
3. **Ngân sách cố định**: chunk 256 token ở Top-4 chỉ đọc ~1.000 token; st1024 giữ trọn bảng theo trang.

> Kiểm định từng bước (Δ, 95 % CI, +/−, p): [significance_report.md](../03_probabilistic_audit/results/significance_report.md) mục 1.
> Lưu ý: bước `L3 → v2/R0` **gộp 2 yếu tố** (sửa parser Docling + cắt st1024), chưa tách.
> Đối chiếu với hai bài báo gốc: [PAPER_BASELINE_COMPARISON.md](PAPER_BASELINE_COMPARISON.md).
