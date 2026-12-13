# ws5_cap: mốc tham chiếu khi giới hạn 5 báo cáo mỗi sổ tay (11/12/2026)

Sản phẩm cho tối đa 5 tài liệu trong một sổ tay, nhưng 127/200 câu MultiDoc-200 nằm trong không gian 6–9 báo cáo.
`run_d8_exact.py` giới hạn mọi không gian ở 5 báo cáo (giữ báo cáo cần thiết, rồi báo cáo kế hoạch đã lưu nêu tên, rồi điền ngẫu nhiên theo mã câu) và chạy lại với 16/3.984 cặp tái xếp hạng còn thiếu được chấm bù trực tiếp trên máy chủ GPU từ xa hai GPU Tesla T4 (kiểm đối chiếu 5 cặp có sẵn: độ lệch tuyệt đối lớn nhất `0,000528`; lưu riêng tại `qwen_scores_d8_remote.jsonl`, không sửa kho lưu đệm gốc). Số cặp thiếu: **0**.

| Cấu hình | Báo cáo trong không gian (gốc → giới hạn) | PageCompl toàn bộ | Phát triển | Kiểm tra | Ghi chú |
|---|---|---|---|---|---|
| Kho chung, chỉ vector, 6 đoạn | 6,17 → 4,78 | 17,11 % (32/187) | 17,05 % | 17,24 % | chính xác, khớp tuyệt đối với bản gốc |
| Kho chung + chấm lại | 6,17 → 4,78 | 34,22 % (64/187) | 30,23 % | 43,10 % | chính xác (0 cặp thiếu; đã chấm bù 16/3.984 cặp trên GPU từ xa; bản gốc 33,16 %) |
| Cấu hình cuối (kế hoạch đã lưu) | 2,14 báo cáo được tìm | 90,37 % (169/187) | 93,02 % | 84,48 % | 0 cặp thiếu; không đổi so với bản gốc |

Nhận xét: bớt báo cáo nhiễu (trung bình 6,17 → 4,78 báo cáo mỗi câu) gần như không giúp các cấu hình không có *planner*; kết quả cấu hình cuối không phụ thuộc vào cỡ không gian vì *planner* đã chọn trung bình 2,14 báo cáo.
