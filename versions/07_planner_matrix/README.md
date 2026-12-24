# 07 — Có và không có planner, cùng kho đoạn cuối, mã `main` 4bcd4fd (18/12/2026)

Số mới nhất cho phần truy xuất của đồ án bản v2. Mọi số nằm trong `NUMBERS.md` (sinh bằng `report_numbers.py`, không sửa tay).

- `RULE.md`: luật so sánh viết trước khi đo.
- `check.py`: kiểm tra bộ đo trước khi đo (`results/check.log` = ALL CHECKS PASS).
- `matrix.py`, `run_multi.py`, `run_extra.py`, `run_curve.py`, `run_ablation.py`: MultiDoc-200 (187 câu).
- `run_single.py`, `extra_numbers.py`, `neutral.py`: FinanceBench (150 câu).
- `results/*.jsonl`: kết quả từng câu; `work/`: nhật ký chạy và điểm tái xếp hạng đã lưu.
- `_lab/`: bản chép bộ chạy chung (GPU từ xa, điểm lưu đệm, kế hoạch planner đã lưu, các phép làm sai planner có chủ ý).

Chạy lại không cần GPU: mọi cặp tái xếp hạng đã có trong `_lab/work/qwen.jsonl` và `work/qwen_fb.jsonl`.
Ví dụ `plan_full_13k` và `pool_full_13k` chạy lại từ thư mục này trùng 187/187 câu, từng đoạn.

Số cũ của tìm chung trong sổ tay (kho đoạn cũ) đã chuyển vào `02_multi_doc/v0_shared_no_planner/old/` và `06_external/ws5_cap/old/`.
