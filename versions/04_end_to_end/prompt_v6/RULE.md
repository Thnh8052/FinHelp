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
