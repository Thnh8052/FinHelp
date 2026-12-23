# Chạy lại 8 câu trả lời sai, mỗi bản sửa đúng một quy tắc: luật viết trước (23/12/2026)

Haiku 5.5 low, mỗi lượt một tác tử, cùng đoạn trích, tên lượt trung tính. Sau khi viết xong câu trả lời, tác tử ghi thêm một tệp lý do (`logs/rerun/`). Không gọi API.
Nền (prompt hiện tại): lượt cũ + 2 lượt mới = 3 lượt mỗi câu. Bản sửa: 3 lượt mỗi câu.

| Bản | Quy tắc sửa | Câu thử | Lượt đúng khi |
|---|---|---|---|
| R9 | 9: tỷ số giữa số cả năm và số dư | e004, e199 | dùng số dư bình quân (9.04 / 11.15 %; 3.76 / 4.65), hoặc đưa cả hai |
| R10 | 10: phạm vi hơi khác thì vẫn tính và nói rõ | e008, e205 | e008: 2021 = 21.1 %; e205: có tỷ trọng 2019 kèm lưu ý, hoặc 2.0 / 1.9 tỷ |
| R6 | 6: ưu tiên số mà báo cáo mô tả đúng lời câu hỏi | e205 | 2.0 / 1.9 tỷ và 75 / 89.5 % |
| R18 | 18: có nhiều cách chia thì nêu từng cách | e106 | nêu ba mảng 39 / 35 / 26 % là trên 20 % |
| R11a | 11: điều nói bằng lời không phải là thiếu | e128 | nói tỷ lệ chi phí lương tăng |
| R11b | 11: số không in nhưng suy ra được từ các dòng in thì tính | e234 | EBIT điều chỉnh âm (−1,935,362 nghìn) |
| R21 | 21: làm theo điều kiện câu hỏi đặt ra | e151 | nói biên lợi nhuận gộp không hợp với công ty thẻ và vì sao |

Kết luận: quy tắc là nguyên nhân (hoặc chỗ thiếu) khi bản sửa đúng 3/3 và nền đúng nhiều nhất 1/3. Nền đúng từ 2/3: lỗi ngẫu nhiên, không sửa prompt. Bản sửa đúng nhiều nhất 1/3: không phải do quy tắc đó.
