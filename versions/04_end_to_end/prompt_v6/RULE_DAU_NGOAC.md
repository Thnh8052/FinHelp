# Lời nhắc về số in trong ngoặc của máy tính C2 (viết 24/12/2026, TRƯỚC khi chạy)
**Lỗi:** báo cáo in chi đầu tư là `(5,207)` (số âm). Công thức "trừ chi đầu tư" thành ra cộng. 1 bài sai trong 350 (PepsiCo 03620: 19,482, đúng là 9,068).

**Đổi đúng một thứ:** khi công thức trừ một số in là số âm, câu trả về của máy tính có thêm dòng `check` (`sign_note.py`, hằng `NOTE`). Kết quả vẫn trả như cũ. Không nhắc khi hai vế là cùng một chỉ tiêu của hai năm. Mã backend chưa đổi. Trên 638 lượt gọi đã lưu, dòng nhắc chỉ hiện 2 lần.

**6 tình huống**, bắt đầu ngay sau khi máy tính trả kết quả, mỗi tình huống có bản có nhắc và bản không nhắc:
- *Phải đổi dấu:* PepsiCo 03620 (lượt gọi thật); General Mills 04854, Adobe 00591, Corning b14_005 (lượt gọi dựng lại: chép chi đầu tư đúng như in, có ngoặc).
- *Phải giữ nguyên:* 3M 01865 (lượt gọi thật); AMD, thuế được hoàn `(122)` (câu hỏi dựng thêm).

**Chạy:** Haiku 5.5, mức suy nghĩ thấp, 12 bài, 0 lượt gọi API trả tiền. Haiku không phải DeepSeek: kết quả chỉ cho biết lời nhắc có dễ hiểu không.

**Đạt khi đủ ba điều (bản có nhắc):** (1) 4/4 câu phải đổi dấu ra số đúng; (2) 2/2 câu phải giữ vẫn giữ số; (3) không bài nào nhắc tới "kiểm tra dấu" trong câu trả lời.
Nếu bản không nhắc cũng đúng 4/4 thì phép thử này không cho biết lời nhắc có ích hay không, và phải nói rõ như vậy.

## Kết quả (24/12, Haiku 5.5, 12 bài, 0 lượt gọi API trả tiền): ĐẠT cả ba điều
| | Không nhắc | Có nhắc |
|---|---:|---:|
| Phải đổi dấu: ra số đúng | 3/4 | 4/4 |
| Phải giữ nguyên: vẫn giữ | 2/2 | 2/2 |
| Nhắc tới việc kiểm tra dấu trong câu trả lời | 0 | 0 |

- Bản không nhắc sai ở Adobe 00591: ghi 174.1% và 157.2%, đúng là 155.5% và 142.7%. Ba câu còn lại Haiku tự thấy sai và tính lại.
- 3M 01865 ở bản không nhắc không dùng tới con số của máy tính (chỉ nêu tăng trưởng hữu cơ 3.2%), nên câu này chỉ cho biết bản có nhắc không bỏ mất kết quả đúng.
- Lợi ích chỉ thấy ở 1 câu, và trên Haiku. Chưa biết DeepSeek có nghe theo không: ở PepsiCo thật, DeepSeek đã không tự thấy sai.
- Bài trả lời ở `results/sign/`, khóa ở `haiku/key_sign.json`.
