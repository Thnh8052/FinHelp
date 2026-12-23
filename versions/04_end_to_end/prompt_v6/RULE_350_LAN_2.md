# Chạy lại 350 câu với prompt v6 đã chốt (viết 23/12/2026, TRƯỚC khi chạy)
Haiku 5.5 mức thấp, mỗi câu một tác tử riêng, một lượt, 0 lượt gọi API. Prompt là bản chốt (SYSTEM_V6 7057a9fe...), ghi chú và máy tính hiện tại (chưa có C2). Cùng 350 câu, cùng thứ tự (seed 350) với lần 1; khóa đáp án nằm ngoài thư mục chạy.
Câu trả lời được chấm **như người dùng thấy**: đã qua ba chỗ sửa bằng mã (thẻ `<answer_meta>`, trỏ lại nguồn, chữ đậm). Báo riêng số câu mỗi chỗ sửa có tác động.

**Nội dung, theo đáp án và theo ý người hỏi:**
- *Đúng*: trả lời đúng điều được hỏi, số chính và kết luận khớp đáp án (chênh do làm tròn thì được).
- *Đúng, đáp án có vấn đề*: khác đáp án nhưng đoạn trích cho thấy đáp án sai hoặc tranh cãi, hoặc bài dùng một công thức chuẩn khác và nói rõ. Ghi riêng, KHÔNG cộng vào "đúng".
- *Sai*: số hoặc kết luận sai; thiếu một phần được hỏi mà tài liệu có; dùng sai công thức chuẩn hoặc không theo công thức người dùng đưa.
- *Thiếu trang*: đoạn trích không có số cần, bài nói rõ là thiếu. Không tính đúng, không phải lỗi của bước trả lời.

**Trình bày, ghi từng câu:** thông tin thừa, lặp cùng kết quả, câu không có nguồn, không có nút nguồn nào, bảng hoặc chữ hỏng, khó hiểu với người dùng, nói tới "đoạn trích" hay công cụ.

**So với lần 1** (310 đúng): Haiku dao động giữa hai lượt nên chênh vài câu không nói được gì; câu lần 1 đúng mà nay sai được đọc lại từng câu.
**Đề xuất sửa prompt** chỉ khi một lỗi lặp ở từ 3 câu trở lên.
