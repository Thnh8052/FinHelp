# Lượt đo trên mã chốt (tag `thesis-freeze-2026-12-13`), 13/12/2026

Cùng mô hình (deepseek-flash, chế độ có công cụ, prompt v5), cùng bộ chấm (`judge.py`, sai số 2 %). Đoạn trích đọc từ lưu đệm truy xuất; chỉ bước viết câu trả lời và bước chấm gọi API.
Chi phí: trả lời 1,827 USD + kiểm công ty ngoài sổ tay 0,019 USD + chấm 0,149 USD ≈ 2,0 USD.

| Lượt | Thư mục | Đúng | Sai | Không trả lời |
|---|---|---|---|---|
| Hệ thống, FinanceBench 150 | `results/single_tag` | 120 | 29 | 1 |
| Hệ thống, MultiDoc-200 | `results/multi_tag` | 180 (dev 128/140, test 52/60) | 19 | 1 |
| MultiDoc-200, không tài liệu | `results/multi_own_knowledge_tag` | 57 (dev 43, test 14) | 140 | 3 |
| MultiDoc-200, cấp sẵn trang bằng chứng chính | `results/multi_oracle_pages_tag` | 184 (dev 128, test 56) | 16 | 0 |

- So với lượt 10/12 (mã trước khi chốt): FinanceBench 123 → 120 (13 câu đổi nhãn: +4 / −7, request giống hệt → dao động của mô hình); MultiDoc-200 181 → 180 (18 câu đổi nhãn: +8 / −9). 4 câu có ghi chú khác do PR #37 (`mdg_b12_008`, `mdg_b15_012`, `mdg_b20_001`, `mdg_b20_005`) đều đúng ở cả hai lượt. `mdg_b15_012`: luật mới chọn Costco FY2015 nhưng đoạn trích là lưu đệm của luồng cũ.
- Bootstrap ghép cặp (10.000 lần, seed 20261213): hệ thống − truy xuất nền FinanceBench +33,33 [+25,32; +42,00] (+54/−4); − cấp sẵn trang FinanceBench −6,67 [−12,00; −2,00] (+2/−12); MultiDoc-200 − không tài liệu +61,50 [+54,50; +68,50] (+125/−2); − cấp sẵn trang −2,00 [−6,51; +3,00] (+10/−14).
- Nguyên nhân câu không đúng: FinanceBench 30 = định nghĩa 9, thiếu phần 8, sai số 8, sai kết luận 3, không trả lời 2 (13 thiếu bằng chứng theo Compl@6; 12 thành đúng khi cấp sẵn trang). MultiDoc-200 20 = định nghĩa 10, sai số 4, thiếu phần 3, sai kết luận 1, nhầm công ty/kỳ 1, không trả lời 1 (4 thiếu bằng chứng theo PageCompl; 14 thành đúng khi cấp sẵn trang).
- Kiểm truy xuất trên tag (`run_all_verify.py`, `versions/verify.log`): PageCompl của v4 không đổi (169/187); chọn khít báo cáo 96,26 → 96,79 %, số báo cáo trung bình 2,14 → 2,13 (PR #37 sửa `catalog_route.py`); các file `metrics.json`/`per_question.jsonl` của v2, v3, v4 và `steps/` là kết quả tính lại trên tag. `01_single_doc/v1_docling_sliding` lần đầu dừng với mã lỗi bộ nhớ (3221225477) vì worktree thiếu thư mục `work/` (vector đã tính sẵn) nên chương trình tự nạp mô hình trên máy; sau khi nối thư mục `work/` của thư mục chính, chạy lại 14/12: PASS, mọi giá trị giống hệt (lệch 0,00).
- Mức bám nguồn cấp văn bản chấm lại 14/12 (`06_external/faithfulness/README_tag.md`, 0,3565 USD): bám hoàn toàn 201, một phần 106, không bám 37 (10,8 %), mâu thuẫn 20; chỉ 209/344 câu cùng nhãn với lần chấm trước.
