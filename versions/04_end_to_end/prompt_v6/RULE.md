# Đo prompt v6 với prompt v5 (viết ngày 23/12/2026, trước khi chạy)

- **So gì:** chỉ khác chữ của prompt. Hai bên dùng cùng đoạn trích (lượt chính thức 13/12), cùng ghi chú (mã sau bước 1), cùng mô hình, cùng máy tính, chạy xen kẽ cùng lúc.
- **Câu hỏi:** FinanceBench 150 câu và bộ nhiều báo cáo 200 câu. Câu mà mã trả lời bằng câu cố định thì không gọi mô hình: giống nhau ở hai bên, chấm một lần và tính cho cả hai.
- **Chấm:** đúng/sai bằng `gpt-6-luna` (bộ chấm của lượt chính thức); bám nguồn bằng bộ chấm ngày 11/12, cùng mô hình chấm.
- **Lượt:** tối đa 3 lượt mỗi bên, dừng lại báo sau từng lượt.

## Sau lượt 1
Dừng hẳn nếu v6 **kém rõ**: tổng số câu đúng thấp hơn v5 quá 10 câu (khoảng hai lần độ dao động khi gửi lại đúng một yêu cầu), hoặc FinanceBench dưới 115.

## Đạt (trung bình các lượt đã chạy, đủ 3 lượt)
1. FinanceBench từ 120 trên 150 trở lên **và** không thấp hơn v5.
2. Bộ nhiều báo cáo không thấp hơn v5.
3. Số câu hỏng (trống, bị chặn, lộ mã gọi công cụ) không nhiều hơn v5.

## Chỉ báo, không quyết
Số từ, câu bám nguồn hoàn toàn, câu có mâu thuẫn, khối JSON hỏng, câu có mục "Notes", thời gian, chi phí, số câu đổi kết quả.

## Câu chưa ai xem
Câu chưa từng dùng ở VT-14 đến VT-16 chỉ được đếm trong tổng. Báo cáo không in mã, không đưa vào phần đọc tay, để 20 câu kín vẫn còn dùng được.

## Sửa ngày 23/12, sau khi bật C2, TRƯỚC khi có câu trả lời nào của phép đo này
- **So gì:** bản mới = prompt v6 + máy tính C2; bản cũ = prompt v5 + máy tính thường, như người dùng đang chạy. Đoạn trích, ghi chú, mô hình như nhau. Kết quả nói về cả gói, không tách riêng phần của prompt và phần của C2.
- **Cách chạy:** hai bên thay phiên theo từng khối 20 câu, không cùng lúc, vì prompt là một công tắc chung cho cả chương trình. Lượt chính thức đầu tiên lưu ở `results/run2` (`run1` là 23 câu thử của bản prompt cũ hơn).
- **Chấm:** đúng/sai bằng `gpt-6-luna` cho cả 688 câu; sau đó đọc tay với đáp án và đoạn trích mọi câu bộ chấm cho sai, và mọi câu hai bên lệch nhau. Báo cả điểm máy và điểm sau khi đọc tay; ngưỡng đạt ở trên tính theo điểm máy. Chấm bám nguồn: chưa chạy, hỏi chủ dự án nếu cần.
- **20 câu kín:** hết kín từ khi Haiku chạy đủ 350 câu, nên mục "Câu chưa ai xem" không còn áp dụng. Cả 350 câu đã được dùng khi sửa prompt, nên điểm của bản mới có thể hơi cao so với câu hỏi mới hoàn toàn.
- **Từng lượt một:** dừng và báo sau mỗi lượt.

## Sửa ngày 24/12, TRƯỚC khi có câu trả lời nào của phép đo này (chủ dự án duyệt Đ1, Đ2, Đ4)
Phần này thay cho "Lượt", "Sau lượt 1" và "Đạt" ở trên.
- **Chấm:** đúng/sai bằng `gpt-6-luna`. KHÔNG chấm bám nguồn. Mọi câu trả lời được đọc tay với đáp án và đoạn trích (đúng sai, thông tin thừa, lặp, cách trình bày) rồi báo lại chủ dự án.
- **Che tên khi đọc:** lệnh `read` xáo các bài và thay tên bản cũ/bản mới bằng nhãn A001, A002…; tệp khóa `read_key.json` chỉ mở sau khi đã ghi xong điểm. Hai bài của cùng một câu nằm ở hai nửa khác nhau. Người đọc vẫn có thể đoán bên nào qua cách viết, nên đây là giảm thiên vị, không phải loại hẳn.
- **Dừng, không dùng bản mới:** tổng thấp hơn bản cũ quá 10 câu, hoặc FinanceBench dưới 119 (trước khi nới prompt chấm: 115).
- **Đạt sau một lượt:** FinanceBench từ 124 (trước khi nới: 120); tổng không thấp hơn bản cũ quá 5 câu; số câu hỏng không nhiều hơn bản cũ; và đọc tay không thấy kiểu sai số liệu mới nào ở từ 3 câu trở lên.
- **Còn lại là chưa rõ:** báo số, chủ dự án quyết có chạy lượt 2 không. Có nhiều lượt thì lấy trung bình.
- **Vì sao là 5:** hỏi lại y nguyên 60 câu, 8–17 % đổi điểm; với 344 câu, hai lượt của cùng một bản lệch nhau tới 10–15 câu do may rủi. Mức 5 cho hai bản ngang nhau qua khoảng 8 trên 10 lần, và chặn bản kém 10 câu khoảng 7–8 trên 10 lần.

## Sửa tối 24/12, TRƯỚC khi có câu trả lời nào của phép đo này: đoạn trích theo cách tìm kiếm hiện tại
Ngày 23/12 chủ dự án bỏ lượt tìm bằng câu hỏi gốc trên mọi báo cáo cùng lúc, nhưng bộ chạy vẫn lấy đoạn trích của lượt chính thức 13/12, lúc còn lượt tìm đó. Nay cả hai bên dùng `excerpts_today.json`.
- **Khác gì:** trong 194 câu nhiều báo cáo có đoạn trích, 149 câu y hệt, 21 câu chỉ khác thứ tự, 24 câu khác 1 đến 4 đoạn. FinanceBench không đổi.
- **Kiểm:** bật lại lượt tìm đã bỏ thì ra đúng đoạn trích ngày 13/12 ở 193 trên 194 câu (câu còn lại, mdg_b15_012, bản cũ tìm thừa báo cáo Costco 2019); tắt đi thì khớp 187 trên 187 câu đã đo cho đồ án.
- **Hệ quả:** hai bên v5 và v6 vẫn so công bằng. So với 300/350 ngày 13/12 thì khác cả mô hình (DeepSeek đổi bản ngày 14/12) và 45 câu có đoạn trích khác, nên chỉ để tham khảo.

## Prompt chấm nới 3 câu (chủ dự án duyệt tối 24/12, viết TRƯỚC khi chấm lại)
- **Đổi gì:** (1) chi tiết đáp án nêu thêm mà câu hỏi không hỏi thì được thiếu; (2) chênh do làm tròn gồm cả tính từ số đã làm tròn; (3) định nghĩa khác nhưng ra cùng số thì đúng. Chữ đầy đủ ở `run_v6.py`; `judge.py` và điểm của ngày 13/12 giữ nguyên.
- **Thử:** chấm lại 350 câu trả lời đã lưu ngày 13/12, tối đa 0.10 USD (`results/regrade/`). Câu nào đổi điểm thì chấm thêm 2 lần bằng câu chữ CŨ, để biết đổi do chữ mới hay do máy chấm dao động.
- **Nhận chữ mới khi:** đọc tay mọi câu đổi điểm và 20 câu "đúng" chọn ngẫu nhiên, không quá 1 câu được cho đúng mà thật ra trả lời sai điều được hỏi. Không đạt thì quay về chữ cũ.
- **Ngưỡng FinanceBench** của lượt đo tăng đúng bằng số câu mà lượt 13/12 tăng khi chấm lại (120 cộng phần tăng; mức dừng 115 cũng vậy). Mức "thua v5 không quá 5 câu" giữ nguyên.

**Kết quả chấm lại (24/12, 0.077 USD): NHẬN chữ mới.** Lượt 13/12: FinanceBench 120 → 124, nhiều báo cáo 180 → 185, tổng 300 → 309.
- 11 câu đổi điểm (10 lên, 1 xuống). Chấm thêm 2 lần bằng chữ cũ: 4 câu lên vẫn bị cho sai cả hai lần, nên đổi do chữ mới (00956, 00215, mdg_b03_010, mdg_b16_007); 4 câu lên lại được cho đúng cả hai lần, tức do máy chấm dao động (00684, mdg_b04_004, mdg_b08_001, fb_expert_014); 3 câu lúc đúng lúc sai (00460, 00735, 05718).
- Đọc tay 10 câu lên điểm: 9 câu đáng đúng. 1 câu chấm quá dễ (00735 PepsiCo: câu trả lời nói còn thiếu trang để kết luận). 20 câu "đúng" chọn ngẫu nhiên (đọc phần cuối và kết luận): không có câu nào sai. Đúng mức cho phép (không quá 1).
- Chưa đều tay: tỷ số thanh toán nhanh tính theo định nghĩa khác, đúng chiều tăng: AMD được cho đúng, Amcor (00799) vẫn bị cho sai. Sửa khi đọc tay, cùng một tiêu chí cho cả hai bên.
- Ngưỡng mới: đạt từ 124, dừng dưới 119.
