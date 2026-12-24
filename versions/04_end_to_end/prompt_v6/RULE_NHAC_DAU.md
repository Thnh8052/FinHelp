# Nhắc chung về dấu trong prompt (viết 24/12/2026, TRƯỚC khi chạy)
Thay cho `RULE_DAU_NGOAC.md` (lời nhắc nêu tên số): chủ dự án thấy lời nhắc đó quá sát một lỗi.
**Đổi đúng một thứ,** trên bản sao tin nhắn gửi mô hình: trong `TOOL_LINES_V6`, sau "keep the sign it returns." thêm "Before calling it, check the signs: a figure printed in brackets is negative." Mã chưa đổi.

**6 câu, viết từ đầu, DeepSeek, mỗi bên 3 lượt, hai bên thay phiên:** 36 bài, khoảng 80 lượt gọi, tối đa 0.15 USD.
- Phải trừ khoản chi in trong ngoặc: PepsiCo 03620 (câu từng sai), General Mills 04854, Adobe 00591, Corning b14_005.
- Trừ một số lỗ là đúng: AMD b16_005, MGM b19_004.

**Đạt khi đủ ba điều:** (1) PepsiCo có nhắc đúng ít nhất 2/3 và đúng nhiều hơn bản không nhắc; (2) năm câu còn lại không có thêm bài sai; (3) không bài nào nhắc tới việc kiểm tra dấu.
**Không kết luận được** nếu bản không nhắc đã đúng PepsiCo từ 2/3. **Không đạt:** không đưa vào mã.

## Kết quả (24/12, 36 bài, 76 lượt gọi, 0.053 USD, 0 lỗi máy): ĐẠT cả ba điều
| | Không nhắc | Có nhắc |
|---|---:|---:|
| PepsiCo 03620 (đúng là 9,068) | 0/3 (cả ba ra 19,482) | 3/3 |
| Năm câu còn lại, đúng số | 15/15 | 15/15 |
| Nhắc tới việc kiểm tra dấu | 0 | 0 |

- Với lời nhắc, mô hình vẫn chép `(5,207)` như in nhưng viết dấu cộng trong công thức.
- AMD và MGM: trừ một số lỗ vẫn làm đúng, không bị lời nhắc làm lật dấu.
- Một bài không nhắc của AMD mở đầu "No" dù số cho thấy cải thiện mỗi năm; bản có nhắc không có bài nào như vậy.
- Giới hạn: chỉ một câu từng sai, ba lượt ở nhiệt độ 0 gần giống nhau, nên đây là bằng chứng cho đúng kiểu lỗi này, chưa phải cho mọi lỗi dấu. Ảnh hưởng lên các câu khác chưa đo ngoài 5 câu này.
- Bài trả lời: `results/sign/deepseek.jsonl`.
