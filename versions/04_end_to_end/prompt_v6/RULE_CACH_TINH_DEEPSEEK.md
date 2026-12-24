# Mã tự viết phần "Cách tính" trên DeepSeek (viết 24/12/2026, TRƯỚC khi chạy)
Tiếp theo `RULE_CACH_TINH.md`. Chủ đề tài duyệt 24/12: 80 bài, chặn 0.20 USD.

**Hai bên, cùng câu hỏi, cùng đoạn tài liệu, DeepSeek, một lượt:**
- `now`: prompt v6 + C2 như trong mã (đã có câu nhắc dấu); mô hình tự viết phần tính.
- `code`: quy tắc 16 bảo không viết phép tính, bỏ nhãn "Cách tính" ở yêu cầu tiếng Việt, máy tính có thêm ô bắt buộc `label`; mã viết phần tính (`proto_cach_tinh.py`) từ các lượt gọi máy tính.

**40 câu:** 33 câu tiếng Anh bốc ngẫu nhiên (seed 2412; 16 FinanceBench, 17 nhiều báo cáo) trong các câu lượt 350 có lượt gọi `calculate` ra kết quả, bỏ 20 câu đã thử trên Haiku; 7 câu tiếng Việt cần tính (e270 e271 e275 e284 e285 e296 e302).

**Đạt khi đủ sáu điều (đọc tay cả 80 bài, đối chiếu đáp án và tài liệu):**
1. Số bài đúng của `code` không kém `now` quá 1, và không bài nào sai vì thay đổi này.
2. Nhiều nhất 2 bài của `code` còn tự viết phép tính.
3. Ít nhất 36 bài của `code` có tên số đọc hiểu được, đúng ngôn ngữ câu hỏi (bài không gọi máy tính thì không tính là hỏng).
4. Số bài có một số lặp từ 3 lần ở `code` nhiều nhất bằng nửa `now` (đếm bằng mã, không kể phần mã viết).
5. Số bài có kết quả ở kết luận mà không có dòng tính: `code` không nhiều hơn `now`. (Quy tắc lượt Haiku đòi 0; đổi thành so hai bên vì lỗi này có sẵn ở khoảng 25 trên 286 bài của cách hiện tại. Đổi trước khi chạy.)
6. Thời gian trả lời trung vị của `code` không chậm hơn `now` quá 1 giây.
**Đạt:** xin duyệt làm trong mã (backend và giao diện). **Không đạt:** nêu chỗ hỏng, không đưa vào mã.
Giới hạn: một lượt mỗi câu; người chấm biết bài nào của bên nào vì hai dáng bài khác nhau.

## Kết quả (24/12): KHÔNG ĐẠT (điều 2). Chạy được 20 trên 40 câu
Dừng ở câu 20 để không vượt 0.20 USD: tiêu 0.159 USD (0.127 đã lưu + khoảng 0.032 của 7 bài đã trả tiền mà không lưu, do một phép kiểm của bộ chạy dừng trước khi ghi). Mỗi bài tốn khoảng 0.0032–0.0038 USD, không phải 0.0016 như ước tính. 0 bài lỗi. Đọc tay cả 40 bài.

| Điều | now | code | |
|---|---:|---:|---|
| 1. Bài đúng (trên 20) | 18 | 18 | đạt |
| 2. Bài `code` còn tự viết phép tính (tối đa 2 trên 40) | | 5 trên 20 | **không đạt**, 20 câu còn lại không đổi được kết luận |
| 3. Tên số đọc được (cần 90 %) | | 18 trên 20 | vừa đủ |
| 4. Bài có số lặp từ 3 lần (tối đa bằng nửa) | 9 | 4 | đạt |
| 5. Bài có số ở kết luận không có dòng tính | 2 | 1 | đạt |
| 6. Giây, trung vị | 2.8 | 2.8 | đạt |
| Số từ, trung vị | 134 | 117; kể cả phần mã viết 200 | |

- Hai câu không tính là đúng ở cả hai bên: b05_003 (nợ dài hạn 7,576 và 8,644, gồm cả cổ phiếu ưu đãi; đáp án 7,569 và 8,639) và b04_006 (thiếu số cổ phiếu cả năm của Boeing).
- PayPal (00080): đáp án ghi 1.6 tỷ, tài liệu in 57,517 − 45,101 = 12,416; chấm theo tài liệu, cả hai đúng. Bài `code` có một câu lập luận sai ("21,160 … would fall short of … 4,994"); một lần, không gắn được với thay đổi.
- Điều 2: b16_003 viết công thức; b14_007, 03856 viết phép tính; 06247 viết các bước; 00080 viết phép trừ trong ngoặc.
- `label` bị bỏ trống ở 2 bài dù là ô bắt buộc: tên hiện ra "LM repurchases 2019", "notes 2018".
- expert_010: câu không cần tính nhưng mã vẫn hiện phép cộng sáu đợt trái phiếu = 15, không liên quan câu hỏi.
- Còn lỗi hiển thị chưa sửa: 3.744301 hiện thành 3.74 nên người đọc tính lại không ra 1,869.77.
**Kết luận:** không đưa vào mã.
Chủ đề tài đồng ý dừng ý tưởng này (24/12).
