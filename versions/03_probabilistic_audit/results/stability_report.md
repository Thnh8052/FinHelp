# Đánh Giá Độ Ổn Định Xác Suất (3 Lần Gọi LLM Độc Lập)

- **Seed lấy mẫu phân tầng:** `20261130` (`deepseek-flash`, 3 lượt gọi độc lập không dùng cache giữa các lượt).
- **Nhánh 1 (Single-Doc `v3_chandra_final`):** 30 câu FB150 (10 câu / loại câu hỏi), Mean Chunk Jaccard giữa 3 lượt = **0.7739**.
- **Nhánh 2 (Multi-Doc `v4_winrank10_chandra`):** 30 câu tập `test` Gold v2, Mean Chunk Jaccard giữa 3 lượt = **0.8632**.

| Nhánh & Version | Chỉ số | Run 1 | Run 2 | Run 3 | Mean ± Std | Min–Max | Đồng thuận 3/3 | Dao động (Flip) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Single-Doc `v3/R3f` | `strict_R@6` | 90.00% | 93.33% | 93.33% | **92.22% ± 1.57%** | 90.00–93.33% | 26/30 (86.7%) | 4 câu |
| Single-Doc `v3/R3f` | `compl@6` | 86.67% | 90.00% | 90.00% | **88.89% ± 1.57%** | 86.67–90.00% | 26/30 (86.7%) | 4 câu |
| Single-Doc `v3/R3f` | `ctx_union_50` | 90.00% | 96.67% | 96.67% | **94.45% ± 3.14%** | 90.00–96.67% | 28/30 (93.3%) | 2 câu |
| Single-Doc `v3/R2` | `strict_R@6` | 80.00% | 80.00% | 83.33% | **81.11% ± 1.57%** | 80.00–83.33% | 24/30 (80.0%) | 6 câu |
| Single-Doc `v3/R2` | `compl@6` | 66.67% | 70.00% | 76.67% | **71.11% ± 4.16%** | 66.67–76.67% | 22/30 (73.3%) | 8 câu |
| Multi-Doc `v4` | `page_compl` | 86.67% | 83.33% | 83.33% | **84.44% ± 1.57%** | 83.33–86.67% | 28/30 (93.3%) | 2 câu |
| Multi-Doc `v4` | `strict_compl` | 86.67% | 83.33% | 83.33% | **84.44% ± 1.57%** | 83.33–86.67% | 28/30 (93.3%) | 2 câu |
| Multi-Doc `v4` | `ctx_slot` | 90.00% | 90.00% | 86.67% | **88.89% ± 1.57%** | 86.67–90.00% | 29/30 (96.7%) | 1 câu |
