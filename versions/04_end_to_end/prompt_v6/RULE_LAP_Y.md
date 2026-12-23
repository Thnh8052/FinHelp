# Bớt lặp ý: thay một câu trong quy tắc 16 (viết 24/12/2026, TRƯỚC khi chạy)
**Đổi đúng một câu, trên bản sao tin nhắn gửi mô hình** (mã chưa đổi):
- Cũ: "It does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again."
- Mới: "Outside the table, it gives the result once and does not list the inputs or the steps again. Explain a missing figure once; mention it again, in a few words, only when the conclusion would mislead without it."

**45 câu trên DeepSeek, prompt v6 + C2, 1 lượt mỗi câu**, trong 100 câu của `RULE_C2_DEEPSEEK.md`; mốc so là câu trả lời C2 đã có, đoạn trích và ghi chú giống hệt.
- 20 câu lặp: 9 câu nói kết luận hai lần, 11 câu báo thiếu số từ 3 lần (danh sách ở `HAIKU_THU.md` mục 39).
- 10 câu lỗi khác: 8 câu lưu ý thừa về ngày kết thúc năm tài chính, 00917 và 01858 (dài, thừa).
- 15 câu đang tốt, bốc ngẫu nhiên (seed 45) trong các câu đúng và không ghi lỗi trình bày.

**Câu "lặp"** khi phần chữ ngoài bảng nói kết luận hai lần, hoặc nói số thiếu từ 3 lần. Kết quả có trong bảng rồi nói lại một lần ở kết luận thì không phải lặp. Đọc tay, cùng một cách đếm cho cả hai bên.

**Đạt khi đủ ba điều:**
1. Số câu lặp trong 45 câu giảm ít nhất một nửa.
2. Không câu nào từ đúng thành sai (tính cả câu khó: từ tốt thành xấu).
3. Không kết luận nào làm người đọc hiểu nhầm vì giấu chuyện thiếu số.
**Đạt:** đưa câu mới vào mã. **Không đạt:** giữ câu cũ.
Giới hạn: 30 câu được chọn vì đang lỗi, nên một phần mức giảm có thể do ngẫu nhiên; câu lặp mới xuất hiện trong 15 câu tốt cho biết phần nào.

## Kết quả (24/12, 45 câu, 95 lượt gọi, 0.153 USD, 0 lỗi máy): KHÔNG ĐẠT, giữ câu cũ
| | Câu cũ | Câu mới |
|---|---:|---:|
| Nói kết luận hai lần | 9 | 3 (01474 01009 00566) |
| Báo thiếu số từ 3 lần, máy đếm cụm từ | 11 | 8 |
| Báo thiếu số từ 3 lần, đọc tay (một câu văn = một lần) | 4 | 4 |
| Tổng câu lặp, máy / tay | 20 / 13 | 11 / 7 |
| Đoạn từ 110 từ / chữ đậm từ 25 từ / lưu ý năm tài chính | 5 / 7 / 8 | 3 / 3 / 4 |
| Từ mỗi bài ở 15 câu tốt, trung vị | 111 | 95 |

- Điều 1 không đạt: giảm 45 % (máy) và 46 % (tay), cần 50 %. Số 11 ban đầu cao vì máy tính hai vế của một câu văn là hai lần.
- Điều 2 không đạt: mdg_sup_020 từ đúng thành sai (hệ số tiền mặt của Microsoft 1.47 thành 0.16). Bản v6 với máy tính cũ cũng ra 0.16, nên nhiều khả năng là dao động khi chọn công thức, chưa kiểm bằng chạy lại.
- Điều 3 đạt: mọi kết luận thiếu số đều nói rõ là chưa so được.
- Ghi thêm: 01858 tự thêm lý do "ít cổ phiếu hơn do mua lại", tài liệu không nói. 00917 hết câu sai về khấu hao Xilinx. 15 câu tốt: vẫn đúng cả 15, không câu nào thành lặp.
- Giới hạn: một lượt; 30 câu được chọn vì đang lỗi nên một phần mức giảm là ngẫu nhiên.

## Tìm nguyên nhân kiểu "báo thiếu nhiều lần" (24/12, 0 lượt gọi)
Mọi câu báo thiếu từ 3 lần khi đọc tay (mdg_b01_005, 00711, 04103, mdg_b15_011) đều nhận câu trả về của máy tính C2 "tell the user which figure is missing": 4 trên 9 câu có câu này, 0 trên 5 câu thiếu số không có câu này. 04103 nhận hai lần; mdg_b15_011 còn nhận hai ghi chú về cùng một chỗ thiếu. Mẫu nhỏ, mới là giả thuyết.
Đề xuất (chưa làm, chờ duyệt): đổi câu trả về đó, không đụng prompt; thử trên đúng các câu có câu trả về này, cũ và mới, mỗi bên 3 lượt.
