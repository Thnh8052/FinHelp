# 04_end_to_end: chạy cả hệ thống, từ câu hỏi đến câu trả lời được chấm

Thư mục này chỉ giữ **kết quả cuối** (giai đoạn A, 10/12/2026) và code để chạy lại. Mọi lượt cũ nằm trong `_old/`.

## Kết quả cuối

Backend `12e872f`; chế độ trả lời tool, prompt v5, `deepseek-flash`. Cả hai bộ chấm cùng `judge.py` (gpt-6-luna, sai số 2 %, nhãn đúng / sai / không trả lời, trường `cause`).

| Bộ | Đúng | Sai | Không trả lời |
|---|---|---|---|
| FinanceBench 150 (một báo cáo) | 123 (82,0 %) | 24 | 3 |
| Gold v2 200 (nhiều báo cáo); dev 131/140, test 50/60 | 181 (90,5 %) | 19 | 0 |
| Gộp 350 | 304 (86,9 %) | 43 | 3 |

**Độ ổn định của câu trả lời.** Cùng các đoạn, bước viết câu trả lời chạy 3 lần trên mẫu 30 + 30 câu, seed 20261130, cũng là mẫu đã dùng để đo độ ổn định của bước tìm kiếm:
- FinanceBench: 26 / 24 / 26 câu đúng, tức 84,4 % ± 3,1 điểm;
- Gold v2 (test): 25 / 26 / 27 câu đúng, tức 86,7 % ± 2,7 điểm.

Quy ra cả 350 câu, mức dao động khoảng ±5–6 câu.

Tài liệu đi kèm:
- [results/SUMMARY.md](results/SUMMARY.md): bảng do máy sinh. Có thêm nguyên nhân sai và các câu đổi nhãn giữa các lượt.
- [RESULTS_2026-12-10.md](RESULTS_2026-12-10.md): phân tích, so với lượt 08/12, chi phí.

## Cache: vì sao chạy lại không cần GPU

- **Tìm kiếm:** đọc từ kết quả đã lưu.
  - FinanceBench: thứ tự đoạn của `05_latency/vt03_decomposer_thinking` (tách câu hỏi con không suy nghĩ, như production).
  - Gold v2: kế hoạch planner và điểm reranker của v4, khóa trong `_shared/snapshots/`.
  - Muốn kiểm lại riêng bước tìm kiếm thì chạy `versions/run_all_verify.py` (0 GPU, 0 API).
- **Câu trả lời:** mỗi câu được lưu kèm mã băm của đúng request đã gửi. `--mode replay` dựng lại request rồi đọc câu trả lời đã lưu, 0 lời gọi. Nếu prompt, đoạn hoặc ghi chú đổi thì báo `StaleAnswer`.
- **Chấm:** `judge_luna.jsonl` chạy tiếp được nếu bị ngắt; câu đã chấm không bị chấm lại.

## Lệnh (PowerShell, từ thư mục này)

```powershell
# Kiểm tra lại toàn bộ kết quả cuối, 0 USD (khoảng 3 phút)
.\replay_all.ps1
```

```powershell
$py = '..\..\backend\.venv\Scripts\python.exe'
& $py run_e2e.py --config multi --mode dry                                   # ước tính chi phí, không gọi API
& $py run_e2e.py --config single --mode live --pilot 10 --max-usd 0.05 --judge  # chạy thử 10 câu và chấm (TỐN TIỀN)
& $py run_e2e.py --config own_knowledge --mode live --max-usd 0.3 --judge      # một cấu hình đối chứng (TỐN TIỀN)
& $py summarize.py                                                             # tính lại results/SUMMARY.md
```

Câu đã có câu trả lời thì không gọi lại. Muốn chạy mới hoàn toàn một cấu hình thì dời thư mục `results/<cấu hình>` đi chỗ khác trước.

## Các cấu hình (`--config`)

| Cấu hình | Đoạn gửi cho mô hình | Bộ câu | Có kết quả trong `results/`? |
|---|---|---|---|
| `single` | production một báo cáo (BM25 + dense, câu hỏi con, Qwen3, 6 đoạn) | FinanceBench 150 | có, cùng 2 lượt lặp lại |
| `multi` | production nhiều báo cáo (planner, R5, cửa sổ rerank, ngân sách token) | Gold v2 200 | có, cùng 2 lượt lặp lại |
| `single_r3f` | như `single` nhưng câu hỏi con viết khi bật suy nghĩ (R3f cũ) | FinanceBench 150 | chưa |
| `own_knowledge` | không có đoạn nào, mô hình tự trả lời (cận dưới) | FinanceBench 150 | chưa (bản 04/12, chế độ suy nghĩ, ở `_old/`) |
| `oracle_pages` | đúng các trang bằng chứng của gold (cận trên của bước tìm kiếm) | FinanceBench 150 | chưa (bản 04/12 ở `_old/`) |
| `pymupdf_sliding`, `pymupdf_structure`, `production_parser_sliding` | bảng 2×2 bộ đọc PDF × cách cắt đoạn | FinanceBench 150 | chưa (bản 04/12 ở `_old/`) |

Chi phí tham khảo:
- `single` khoảng 0,3 USD; `multi` khoảng 0,9 USD (lượt đầu, chưa có cache); lặp lại 30 câu khoảng 0,03 USD.
- Judge khoảng 0,0002 USD mỗi câu.
- Với các cấu hình khác, chạy `--mode dry` trước để xem trần chi phí.

## Cấu trúc

- `e2e.py`: dựng request như production (luật đầu vào, ghi chú, đoạn), gọi `generate_answer`, kiểm câu trả lời, lưu cache.
- `judge.py`: bộ chấm, chọn bộ đề bằng `--set fb150|gold_v2` và thư mục bằng `--results <thư mục>`.
- `run_e2e.py`: chọn cấu hình và lượt.
- `summarize.py`: tính bảng từ file đã lưu.
- `stores_2x2.py`: các kho đoạn của bảng 2×2 (`e2e.py` dùng một hàm đếm token của nó).
- `stability_sample.json`: mẫu 30 + 30 câu.
- `results/<cấu hình>[_r2|_r3]/`: `answers.jsonl`, `judge_luna.jsonl`, `judge_summary.md`, `live_*.log`, `live_*_manifest.json` (commit, gói, đầu vào), `unlisted.jsonl` (Gold v2).
- `_old/`: các lượt 04/12 (chế độ suy nghĩ), bảng chấm cũ, `fix_trials/`, `review_tables.py`, và lượt thử luật "khoản thay thế" (`subst_trial/`, đã bỏ, TRIED PR-13). Các script trong `05_latency/vt12_calc_tool/` trỏ vào đường dẫn cũ nên không chạy lại được nữa.
- `work/`: các kho đoạn và kết quả tìm kiếm của bảng 2×2. Git bỏ qua thư mục này nên nó chỉ có trên máy.
