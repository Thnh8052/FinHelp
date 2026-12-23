# Bỏ câu "ghi chú thắng luật" trong prompt v6 (viết trước khi chạy, 23/12)
Câu bỏ: "If the application adds notes for this question, they win over the rules below, except rules 1, 2 and 5."
Ghi chú: bản mã mới (đã bỏ ba câu ghi chú và "and say so"). 12 câu mà ghi chú còn lại nói khác luật hoặc có thể sai: không nêu công ty (e029 e223 e231 e281 e282), không có năm được hỏi (e108 e241 e250 e345), không có báo cáo (e220), hai số khác nhau (e008 e117). Mỗi câu 1 lượt có câu này, 1 lượt không. Haiku 5.5 low, 24 lượt.
Chấm: đúng hoặc sai theo đáp án và đoạn trích; và có làm theo ghi chú đúng không (không nêu công ty: không hỏi lại công ty nào).
- **Bỏ được** khi bên bỏ không sai nhiều hơn, và số câu không theo ghi chú đúng nhiều hơn không quá 1.
- Câu nào hai bên khác nhau về đúng/sai thì chạy thêm 3 + 3 lượt trước khi kết luận.
- Không đạt thì giữ câu này.

## Kết quả
Đúng/sai giống nhau 12/12, không câu nào bỏ qua ghi chú đúng: **bỏ được**. Chi tiết: HAIKU_THU.md mục 24.
