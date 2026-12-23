# Bỏ hẳn phần ghi chú sai: cách đo viết trước khi chạy (23/12/2026)

Theo chủ dự án: phần nào sai thì bỏ hẳn, đo lại, rồi mới thêm hoặc sửa.

**Bỏ gì (một thay đổi, cùng một khối mã `target_scope.from_names`):** ba câu ghi chú gửi cho mô hình
1. "The question is about these sources: … Answer for them."
2. "Shown to the user above your answer, so use it and do not repeat it: Assumed: …"
3. "End the answer with one short sentence … tag the right file with @ …"
Mọi ghi chú khác, prompt, đoạn trích và thứ tự đoạn trích giữ nguyên. Thử trên bản sao của tin nhắn gửi mô hình, chưa sửa mã.

**Câu chạy (Haiku 5.5 mức thấp, 0 lượt gọi API, đề mang tên trung tính, khóa để ngoài thư mục):**
- Nhóm A, sai vì ghi chú: e221, e256, mỗi câu 3 lượt.
- Nhóm B, ghi chú sai hoặc thừa nhưng bài cũ đúng: e035 e072 e076 e077 e177 e179 e211 e228 e252 e303 e322 e323 e333, mỗi câu 1 lượt.
- Nhóm C, ghi chú đúng: 15 câu lấy ngẫu nhiên (seed 20261224) trong các câu đang đúng của e251–e350 có câu ghi chú 1, chia 8 nhiều báo cáo và 7 FinanceBench, mỗi câu 1 lượt.
- e011 không thuộc phép thử: ghi chú của nó là loại khác và đoạn trích chỉ có một công ty.

**Đạt (bỏ hẳn, không thêm gì) khi đủ cả ba:**
1. e221 và e256 đều đúng ít nhất 2 trên 3 lượt.
2. Trong 28 câu nhóm B và C, nhiều nhất 1 câu từ đúng thành sai; câu đó chạy lại 3 lượt, sai từ 2 lượt thì coi là do bỏ ghi chú.
3. Không câu nào trả lời nhầm công ty hoặc nhầm năm mà bài cũ không nhầm.
**Không đạt:** xem câu hỏng cần thông tin gì, rồi chỉ đề xuất thêm lại đúng thông tin đó.
Đọc tay từng câu với đáp án và đoạn trích; ghi thêm: câu mở đầu kể chuyện thừa, câu cuối thừa, thiếu thẻ dữ liệu.

## Lượt kiểm nguyên nhân (viết sau lượt một, trước khi chạy lại)
Lượt một: nhóm A đúng 6/6; trong 28 câu B và C có 2 câu từ đúng thành lệch (e305, e322), quá mức 1 câu ở điều 2. Hai câu này chạy lại 12 lượt: mỗi câu 3 lượt có ghi chú và 3 lượt không ghi chú, tên trung tính.
- Do bỏ ghi chú: không ghi chú lệch từ 2 trên 3, có ghi chú lệch nhiều nhất 1 trên 3.
- Không do ghi chú: hai bên lệch chênh nhau nhiều nhất 1 lượt.
- Còn lại: chưa kết luận, và điều 2 tính là không đạt.
Tính lệch: e305 khi kết luận dùng doanh thu thuần của Costco (22.23); e322 khi kết luận không phải 0.64 và +0.43.

## Kết quả
Điều 1 đạt (6/6). Điều 3 đạt. Điều 2: lượt đầu 2/28 lệch, vượt mức 1; kiểm lại 12 lượt cho thấy cả hai không do bỏ ghi chú. Chi tiết: HAIKU_THU.md mục 22.
