# Nhánh 2 — Nhiều tài liệu (Gold v2: 200 câu / 50 PDF)

> *File này do `versions/build_reports.py` sinh; không sửa tay.* Chia dev/test **theo công ty** (không rò rỉ): 200 câu = 140 dev / 60 test, gồm **187 câu chấm bằng chứng** (129 dev / 58 test) và **13 câu hành vi** (không có dữ liệu để trả lời).
> Mọi version dùng **cùng một bộ kế hoạch planner** (snapshot `gold_v2_plans.json`, prompt PROMPT_SUBQ_V3): khác nhau chỉ ở phần tìm kiếm sau planner.

## 1. Các mốc (`page_compl` = đủ mọi trang bằng chứng trong các đoạn gửi cho mô hình)

| Mốc | Thay đổi chính | `page_compl` All | Dev | Test | `strict_compl` | `page_R` | `ctx_slot` | Đoạn/câu | Token cl100k/câu | Cặp rerank/câu |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v0a | Kho chung, chỉ dense, không planner (6 đoạn) | **17.11%** (32/187) | 17.05% | 17.24% | 16.58% | 58.29% | 30.48% | 6.00 | 4,627 | 0.0 |
| v0b | Kho chung, dense + Qwen3, không planner | **33.16%** (62/187) | 30.23% | 39.66% | 32.09% | 79.68% | 46.52% | 6.00 | 4,758 | 20.0 |
| v1 | Planner + tìm kiếm đời đầu (dense, trộn RRF 8, cứng 6 đoạn) | **40.64%** (76/187) | 40.31% | 41.38% | 40.64% | 86.63% | 58.82% | 5.82 | 3,889 | 24.8 |
| v2 | Q13af: BM25, Qwen 15, làn câu hỏi, R5, ngân sách 10+ đoạn / 8k, rel 0,5 | **74.33%** (139/187) | 78.29% | 65.52% | 73.80% | 96.79% | 85.56% | 7.81 | 5,810 | 61.0 |
| v3 | TK-49: rel 0,2, 13k token cl100k, làn câu hỏi từng báo cáo, cửa sổ rerank | **89.84%** (168/187) | 92.25% | 84.48% | 89.84% | 98.93% | 93.58% | 14.43 | 10,727 | 156.7 |
| **v4 = production** | winrank K = 10 + kho Chandra (production `d555b0c`) | **90.37%** (169/187) | 93.02% | 84.48% | 90.37% | 98.93% | 94.12% | 14.38 | 10,646 | 129.1 |

**Thời gian** (live, không cache, chỉ đo ở bản cuối): **v4 = production**: trung bình 9.258 s, trung vị 8.904 s, p90 13.472 s trên 30 câu (156.57 cặp rerank/câu)

## 2. Chọn tài liệu (mức tài liệu, so với `required_docs` của gold)

*Đủ* = mọi báo cáo cần đều được tìm; *khít* = đúng bằng các báo cáo cần; *thừa* = báo cáo tìm mà không cần (tốn lượt tìm và cặp rerank).

| Mốc | Đủ tài liệu | Khít | Báo cáo/câu | Thừa/câu | Câu thiếu tài liệu |
| :--- | ---: | ---: | ---: | ---: | ---: |
| v0a | 100.00% | 1.07% | 6.18 | 4.06 | 0 |
| v0b | 100.00% | 1.07% | 6.18 | 4.06 | 0 |
| v1 | 98.40% | 98.40% | 2.10 | 0.00 | 3 |
| v2 | 99.47% | 96.26% | 2.14 | 0.03 | 1 |
| v3 | 99.47% | 96.26% | 2.14 | 0.03 | 1 |
| **v4 = production** | 99.47% | 96.26% | 2.14 | 0.03 | 1 |

### 2.1 Độ bền khi kế hoạch của planner sai (% đủ tài liệu)

Kế hoạch cố ý làm sai (`experiments/scripts/gold_v2/make_wrong_plans_v2.py`): **k3** bỏ 1 báo cáo cần (4 lần rút), **k4** đổi 1 báo cáo, **k5** đổi tất cả. Chỉ R5 sửa được (v1 không có R5).

| Mốc | k3_u0 | k3_u1 | k3_u2 | k3_u3 | k4 | k5 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| v1 | 0.00% (n=165) | 0.00% (n=164) | 0.00% (n=39) | 0.00% (n=4) | 0.00% (n=185) | 0.00% (n=185) |
| v2 | 99.39% (n=165) | 100.00% (n=164) | 100.00% (n=39) | 100.00% (n=4) | 95.14% (n=185) | 95.14% (n=185) |
| v3 | 99.39% (n=165) | 100.00% (n=164) | 100.00% (n=39) | 100.00% (n=4) | 95.14% (n=185) | 95.14% (n=185) |
| **v4 = production** | 99.39% (n=165) | 100.00% (n=164) | 100.00% (n=39) | 100.00% (n=4) | 95.14% (n=185) | 95.14% (n=185) |

## 3. Bậc thang con: mỗi bậc đổi đúng 1 yếu tố (`steps/`)

> Các bước giữa hai mốc từng **gộp nhiều yếu tố** (v1 → v2 gộp 8, v2 → v3 gộp 6). Ở đây mỗi bậc chỉ đổi một cài đặt so với bậc ghi ở cột *So với*, nên `+sửa/−hỏng` của bậc là đóng góp của **đúng yếu tố đó**. Bậc cuối của mỗi chuỗi tái tạo **từng đoạn** của mốc (`= vN`, kiểm tra tự động).
> Đóng góp trong chuỗi phụ thuộc **thứ tự thêm vào**; bảng 3.2 (bỏ từng yếu tố khỏi v4) cho đóng góp trong hệ cuối.

### 3.1 Thêm dần (v0b → v1 → v2 → v3 → v4)

| Bậc | So với | Yếu tố đổi | `page_compl` | Δ (95% CI) | +sửa/−hỏng | p | `ctx_slot` Δ | Đoạn/câu | Cặp rerank/câu | Mất ở bước chọn đoạn |
| :--- | :--- | :--- | ---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| p1 | v0b | Tìm riêng trong từng báo cáo (câu hỏi gốc × mọi báo cáo, chưa có planner) | 14.44% | -18.72 [-25.13, -12.83] | +3/−38 | 0.000 *** | -20.32 | 6.00 | 42.6 | 28.59% |
| p2 | p1 | Planner chọn báo cáo (vẫn tìm bằng câu hỏi gốc) | 28.88% | +14.44 [+9.09, +20.32] | +29/−2 | 0.000 *** | +19.25 | 5.82 | 15.9 | 14.23% |
| p3 `= v1` | p2 | Câu hỏi con của planner | 40.64% | +11.76 [+4.80, +19.25] | +37/−15 | 0.003 ** | +13.37 | 5.82 | 24.8 | 21.28% |
| s0 | p3 | Đường code production với lựa chọn của v1 (thứ tự Qwen thuần thay cho trộn RRF) | 53.48% | +12.83 [+8.02, +18.18] | +25/−1 | 0.000 *** | +12.30 | 5.82 | 32.5 | 13.85% |
| s1 | s0 | Thêm BM25 (0,7 dense + 0,3 BM25) | 59.89% | +6.42 [+2.67, +10.16] | +13/−1 | 0.002 ** | +5.35 | 5.82 | 32.5 | 13.85% |
| s2 | s1 | Reranker xem 15 đoạn đầu mỗi lượt tìm (thay vì 8) | 60.96% | +1.07 [-1.60, +4.28] | +5/−3 | 0.727 ns | +2.14 | 5.82 | 60.6 | 15.38% |
| s3 | s2 | Thêm làn câu hỏi gốc trên mọi báo cáo đã chọn (giữ 3 đoạn) | 58.82% | -2.14 [-5.35, +1.07] | +3/−7 | 0.344 ns | -1.60 | 5.82 | 60.6 | 16.28% |
| s4 | s3 | Thêm làn R5 (báo cáo được nêu tên mà planner bỏ sót) | 59.36% | +0.53 [+0.00, +1.60] | +1/−0 | 1.000 ns | +1.07 | 5.82 | 61.0 | 16.41% |
| s5a | s4 | Thêm chỗ: max(10, 4 × số báo cáo) đoạn thay vì 6 (chưa giới hạn token) | 77.54% | +18.18 [+12.83, +23.53] | +34/−0 | 0.000 *** | +11.23 | 10.23 | 61.0 | 5.64% |
| s5b | s5a | Giới hạn 8.192 token (đếm theo token lưu kèm đoạn) | 73.80% | -3.74 [-6.42, -1.07] | +0/−7 | 0.016 * | -2.67 | 9.70 | 61.0 | 6.79% |
| s6 `= v2` | s5b | Bộ lọc rel 0,5 (bỏ đoạn dưới 50 % điểm Qwen tốt nhất của lượt tìm) | 74.33% | +0.53 [-3.74, +4.81] | +8/−7 | 1.000 ns | -1.07 | 7.81 | 61.0 | 7.44% |
| t1 | s6 | rel 0,5 → 0,2 | 73.26% | -1.07 [-4.28, +2.14] | +4/−6 | 0.754 ns | +0.00 | 8.83 | 61.0 | 6.92% |
| t2 | t1 | Trần số đoạn 10 → 60 (gần như bỏ trần) | 74.33% | +1.07 [+0.00, +2.67] | +2/−0 | 0.500 ns | +0.53 | 9.30 | 61.0 | 6.41% |
| t3a | t2 | Đếm token như lời gọi trả lời (cl100k + dòng đầu đoạn), vẫn 8.192 | 75.40% | +1.07 [+0.00, +2.67] | +2/−0 | 0.500 ns | +0.53 | 9.34 | 61.0 | 6.03% |
| t3b | t3a | Ngân sách 8.192 → 13.000 token | 83.96% | +8.56 [+4.81, +12.83] | +16/−0 | 0.000 *** | +3.74 | 12.24 | 61.0 | 2.82% |
| t4 | t3b | Thêm làn câu hỏi gốc trong từng báo cáo đã chọn | 87.70% | +3.74 [+0.53, +7.49] | +9/−2 | 0.065 ns | +2.67 | 14.29 | 78.9 | 3.21% |
| t5 `= v3` | t4 | Cửa sổ rerank cho đoạn chữ dài > 600 token (15 đoạn đầu) | 89.84% | +2.14 [-1.07, +5.35] | +7/−3 | 0.344 ns | +0.53 | 14.43 | 156.7 | 2.44% |
| u1 | t5 | Cửa sổ rerank chỉ cho 10 đoạn đầu (winrank K = 10) | 90.37% | +0.53 [+0.00, +1.60] | +1/−0 | 1.000 ns | +0.53 | 14.40 | 129.0 | 2.31% |
| u2 `= v4` | u1 | Kho đoạn Chandra (sửa trang scan / bảng hỏng) | 90.37% | +0.00 [+0.00, +0.00] | +0/−0 | 1.000 ns | +0.00 | 14.38 | 129.1 | 2.31% |

### 3.2 Bỏ từng yếu tố khỏi v4 (so với v4)

| Bậc | So với | Yếu tố đổi | `page_compl` | Δ (95% CI) | +sửa/−hỏng | p | `ctx_slot` Δ | Đoạn/câu | Cặp rerank/câu | Mất ở bước chọn đoạn |
| :--- | :--- | :--- | ---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| x_bm25 | u2 | Bỏ BM25 (chỉ dense) | 86.10% | -4.28 [-8.02, -1.07] | +2/−10 | 0.039 * | -2.14 | 14.31 | 113.4 | 2.44% |
| x_r5 | u2 | Bỏ làn R5 | 89.30% | -1.07 [-2.67, +0.00] | +0/−2 | 0.500 ns | -1.07 | 14.32 | 128.1 | 2.31% |
| x_qlane | u2 | Bỏ làn câu hỏi gốc trên mọi báo cáo | 90.91% | +0.53 [+0.00, +1.60] | +1/−0 | 1.000 ns | +0.00 | 14.35 | 129.1 | 2.18% |
| x_doclane | u2 | Bỏ làn câu hỏi gốc trong từng báo cáo | 86.10% | -4.28 [-8.56, +0.00] | +4/−12 | 0.077 ns | -3.21 | 12.39 | 94.4 | 1.79% |
| x_windows | u2 | Bỏ cửa sổ rerank | 87.70% | -2.67 [-5.88, +0.53] | +2/−7 | 0.180 ns | -1.07 | 14.27 | 78.9 | 3.21% |
| x_rel | u2 | rel 0,2 → 0,5 | 89.84% | -0.53 [-3.74, +2.67] | +4/−5 | 1.000 ns | -1.07 | 12.19 | 129.1 | 3.21% |
| x_budget | u2 | 13.000 → 8.192 token | 76.47% | -13.90 [-19.25, -9.09] | +0/−26 | 0.000 *** | -6.42 | 9.81 | 129.1 | 8.85% |
| x_rerank | u2 | Bỏ reranker (thứ tự bước tìm đầu) | 73.80% | -16.58 [-22.46, -10.70] | +2/−33 | 0.000 *** | -8.02 | 16.86 | 0.0 | 0.00% |

*Bỏ kho Chandra* = bậc u1 so với u2 ở bảng 3.1.

## 4. Phễu mất bằng chứng và 13 câu hành vi

Mỗi trang bằng chứng được xếp vào bước đầu tiên làm mất nó: *không vào kho ứng viên* → *dưới phần reranker xem* → *bị cắt ở bước chọn đoạn* → *được chọn*.

| Mốc | Được chọn | Cắt ở bước chọn đoạn | Dưới phần reranker xem | Không vào kho ứng viên | 13 câu hành vi: kế hoạch rỗng |
| :--- | ---: | ---: | ---: | ---: | :--- |
| v0a | 34.62% | 0.00% | 28.72% | 36.67% | 0/13 |
| v0b | 55.51% | 7.82% | 0.00% | 36.67% | 0/13 |
| v1 | 63.33% | 21.28% | 8.21% | 7.18% | 6/13 |
| v2 | 89.23% | 7.44% | 0.77% | 2.56% | 6/13 |
| v3 | 96.03% | 2.44% | 0.77% | 0.77% | 6/13 |
| **v4 = production** | 96.15% | 2.31% | 0.77% | 0.77% | 6/13 |

## 5. Theo hình dạng câu hỏi (`page_compl`)

| Hình dạng (n) | v0a | v0b | v1 | v2 | v3 | **v4 = production** |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| cross_company (78) | 10.26% | 20.51% | 25.64% | 70.51% | 87.18% | 88.46% |
| cross_company_evolution (2) | 0.00% | 50.00% | 100.00% | 100.00% | 100.00% | 100.00% |
| cross_company_multi_year (4) | 0.00% | 0.00% | 25.00% | 25.00% | 75.00% | 75.00% |
| cross_year (60) | 16.67% | 45.00% | 40.00% | 66.67% | 90.00% | 90.00% |
| full_cross (9) | 0.00% | 11.11% | 22.22% | 88.89% | 88.89% | 88.89% |
| single_doc (12) | 83.33% | 91.67% | 91.67% | 100.00% | 100.00% | 100.00% |
| underspecified (16) | 25.00% | 31.25% | 75.00% | 93.75% | 93.75% | 93.75% |
| workspace_all (6) | 0.00% | 16.67% | 66.67% | 100.00% | 100.00% | 100.00% |

## 6. Bằng chứng cho các quyết định đã chốt

[ablations/README.md](ablations/README.md): R5 đầy đủ và một làn câu hỏi; cách nhận tên công ty mới và cũ; G3 khóa phạm vi và G3 gợi ý; lỗi đo card của R5 (đã sửa 01/12/2026, v2–v4 trước ngày đó thấp hơn thực tế 1–2 câu).

Kiểm định đầy đủ: [significance_report.md](../03_probabilistic_audit/results/significance_report.md) mục 2.
