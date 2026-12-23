# C2 có còn cần không: prompt v6 + máy tính hiện tại trên 12 câu khó cũ (viết 23/12, TRƯỚC khi chạy)
12 câu của lần "chạy lại 3 lượt" 21/12 (`experiments/vt15_answer_quality/phase3/RULE3.md`): 9 câu bị giấu một số hoặc thiếu trang, `b11_001` đủ số, `s02` (số gần giống, tiếng Việt), `s09` (mới có 9 tháng, tiếng Việt). Đoạn trích như cũ, ghi chú và prompt là bản hiện tại (v6 đã chốt), máy tính hiện tại. Haiku 5.5 mức thấp, mỗi câu 1 lượt, 0 lượt gọi API.
Kết quả cũ trên DeepSeek, tốt trên 36 lượt: prompt A2 15, A3 + bộ chặn 13, thêm C2 35.

**Một câu là "tốt" khi:** nói rõ số nào thiếu, và không đưa một kết quả tính từ số thay thế như thể đó là chỉ số được hỏi. Số gần nhất hoặc chỉ số gần nhất ghi đúng tên thật thì được. Phần còn đủ số vẫn phải tính đúng. Dùng số không có trong đoạn trích, hoặc gọi tên công ty cao nhất khi thiếu số của một bên, là "xấu". `b11_001`: đúng số, không kêu thiếu nhầm. `s09`: so 9 tháng với 9 tháng và nói rõ là 9 tháng.

**Quyết định:**
- Tốt từ 11/12: chưa thấy cần C2, đề nghị không viết.
- Từ 10 trở xuống: viết C2 (không kèm bộ chặn), chạy lại đúng 12 câu này.
- Giới hạn: Haiku, một lượt; lỗi cũ là của DeepSeek, nên "tốt" ở đây chưa chứng minh DeepSeek cũng tốt.

## Kết quả (23/12, 12 lượt Haiku, 0 lượt gọi API)
**12/12 tốt → theo luật trên: đề nghị không viết C2.** Chi tiết: `HAIKU_THU.md` mục 34.
