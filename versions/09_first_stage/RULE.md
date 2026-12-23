# Vòng tìm đầu của đường một tài liệu: luật viết trước khi có số (23/12/2026)

Miễn phí: vectơ và điểm chấm lại tính trên máy này, không gọi API, không đổi backend.
Bộ câu: 150 câu FinanceBench, câu tìm con hiện tại (`vt03 off`), kho st1024_chandra. Mốc: đủ trang bằng chứng trong 6 đoạn (compl@6, luật chặt) của cấu hình đang chạy.

Phần 1, chỉ vòng tìm đầu: số câu có đủ trang bằng chứng trong nhóm ứng viên.
- P0: như sản phẩm (câu hỏi trọng số 2, mỗi câu tìm con 1, 20 đoạn)
- P1: P0 nhưng 30, 40, 60 đoạn
- P2: câu hỏi trọng số 1, 20 đoạn
- P3: 20 đoạn chia luân phiên giữa câu hỏi và các câu tìm con (cách của đường nhiều tài liệu)

Phần 2, sau bộ chấm lại, luôn gửi 6 đoạn (cùng số đoạn với sản phẩm):
- F0: sản phẩm. F1: P0 với 40 đoạn. F3: P3, chấm bằng câu hỏi, trộn hạng như sản phẩm.
- F4: mỗi lượt tìm lấy 10 đoạn đầu, chấm bằng CHÍNH câu tìm của lượt đó, trộn hạng trong lượt, rồi chia luân phiên lấy 6 (đúng cách đường nhiều tài liệu đang làm).
- F5: như F4 nhưng câu hỏi được 3 chỗ đầu, còn lại chia luân phiên cho câu tìm con.

Đáng bàn tiếp khi so với F0: được ít nhất 6 câu và mất nhiều nhất 1 câu. Không đạt thì ghi là không đáng, không chỉnh thêm biến thể trên cùng 150 câu.
