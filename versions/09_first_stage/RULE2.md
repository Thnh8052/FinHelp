# Chỗ trống do nén bảng dành cho ai; chấm bằng "câu hỏi + câu tìm con" (luật viết 23/12/2026, trước khi có số)

Chủ dự án đưa địa chỉ GPU ngày 23/12. Chỉ chấm lại bằng Qwen3-Reranker-0.6B trên máy đó, 0 lượt gọi API, không đổi backend. Không nới token.

## A. Đường một báo cáo (150 câu FinanceBench)
Hôm nay: 20 ứng viên, chấm bằng câu hỏi gốc, gửi 6 đoạn, trung bình 4,530 token (bảng chưa nén).
Đã xem trước trên 45 câu có sẵn điểm (3M đến American Express). Vì vậy **kết luận đọc trên 105 câu còn lại**, 45 câu kia chỉ ghi kèm.
Mọi bản dưới đây dùng bảng nén:
- S6, S7, S8: 6, 7, 8 đoạn đầu theo cách chấm hôm nay.
- A61: 6 đoạn đầu + 1 đoạn của các câu tìm con. A52: 5 + 2. A62: 6 + 2.
  Đoạn của câu tìm con: mỗi câu tìm con lấy 10 đoạn đầu của nó, chấm bằng CHÍNH câu đó, trộn hạng như sản phẩm, rồi các câu tìm con lần lượt đưa ra đoạn đầu chưa có.
- A61 và A52 phải không tốn token hơn hôm nay (trung bình). A62 và S8 tốn hơn chút ít: chỉ ghi lại.
Đáng đề xuất: trên 105 câu, được nhiều hơn mất ít nhất 3 câu so với S6, và hơn bản "theo câu hỏi" cùng số đoạn (S7) ít nhất 2 câu. Không đạt thì chọn bản đơn giản S7.
Kiểm lại: chạy cùng phép so với bộ câu tìm con thứ hai (bản chính thức `fb150_subqueries.json`); hướng phải giống nhau.

## B. Đường nhiều báo cáo (187 câu gold v2)
- B0: sản phẩm (câu tìm con chấm bằng chính nó), bảng nén: 174.
- B1: lượt của câu tìm con chấm bằng "câu hỏi gốc + câu tìm con" (cách của MIT Lincoln Lab, TREC 2025). Lượt của câu hỏi gốc giữ nguyên. Khâu chọn giữ nguyên.
Đáng đề xuất: so với B0 được ít nhất 3 câu và mất nhiều nhất 1 câu.

Không chỉnh thêm biến thể trên cùng bộ câu sau khi thấy số.
