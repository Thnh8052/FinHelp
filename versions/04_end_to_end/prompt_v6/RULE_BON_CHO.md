# Bốn chỗ trong prompt v6: P1, P5, P6, P7 (viết 24/12/2026, TRƯỚC khi chạy)
Haiku 5.5 mức thấp, mỗi bài một tác tử riêng, 0 lượt gọi API. Prompt trong mã CHƯA đổi; chữ mới chỉ nằm trên bản sao. Máy tính là C2 của mã hôm nay.

| Chỗ | Chữ đang dùng | Chữ thử |
|---|---|---|
| P5, quy tắc 15 | "give just that answer, as a list or table when several items are asked for, and stop there." | "give a clear, direct answer to the question, as a list or table when several items are asked for. Add only a period match or what a note asks you to say." |
| P6, quy tắc 21 | "...answer for each and ask which one is meant." | "...answer for each and ask which one is meant, unless a note already says which reports to answer for." |
| P7, quy tắc 9 | "...use the average ... when both are in the excerpts, otherwise the closing balance." | thêm: "When several sides are compared and one of them has only its closing balance, use the closing balance for all of them." |
| P1, quy tắc 16 | "...does not list the inputs or the steps again, and a missing figure or a limit already named above is not named again." | "...does not list the inputs or the steps again. If a figure is missing, it says in a few words what that leaves open, without explaining the gap again." |

**Câu hỏi** (cũ và mới, 1 lượt mỗi bên). Bốn chỗ nằm ở bốn nhóm câu khác nhau nên thử chung một bản mới vẫn biết chỗ nào gây ra gì:
- P5: 4 câu có đáp án in sẵn, mỗi câu hai kiểu: gắn thêm ghi chú trang quét hoặc bảng đọc chưa chắc cho mọi đoạn trích (dữ liệu dựng), và không ghi chú.
- P6: 4 câu ứng dụng đã chọn báo cáo giúp (không được hỏi lại), 2 câu dựng với ghi chú "trả lời từng nguồn rồi hỏi lại" (phải hỏi).
- P7: 3 câu dựng: xóa số dư đầu kỳ của một bên khỏi đoạn trích.
- P1: 6 câu thiếu số. Đối chứng: 3 câu tính bình thường.

**Giữ chữ mới của một chỗ** khi nhóm của nó tốt hơn bản cũ và không câu nào trong cả bộ từ đúng thành sai. **Bằng nhau thì giữ chữ cũ**, trừ khi chữ cũ trái thẳng với ghi chú (P5, P6): khi đó đề nghị chữ mới nếu nó không làm hại gì.
**Giới hạn:** Haiku không thay được DeepSeek ở lỗi lặp và lỗi thiếu số, nên với P1 đây chỉ là tham khảo.

## Vòng 1 (24/12, 52 bài): kết quả
| Chỗ | Kết quả | Quyết định |
|---|---|---|
| P7, quy tắc 9 | Chữ cũ: 2 trên 3 câu để hai vế tính khác cách (Oracle 8.8 % số dư cuối kỳ so với 11.2 % số dư bình quân; JPMorgan 19 % in sẵn so với Microsoft 47.1 % tự tính). Chữ mới: cả 3 câu cùng cách. Câu đủ hai số dư vẫn dùng bình quân | Thử lại riêng, vòng 2 |
| P5, quy tắc 15 | Cả hai bên nêu ghi chú đủ 4 trên 4. Chữ mới thêm ý thừa ở 3 trên 8 bài | Bỏ chữ này; thử câu ngắn hơn, vòng 2 |
| P6, quy tắc 21 | Cả hai bên: 4 trên 4 không hỏi lại khi ghi chú bảo đừng hỏi, 2 trên 2 hỏi lại khi ghi chú bảo hỏi | Giữ chữ cũ |
| P1, quy tắc 16 | 6 câu tôi chọn không dùng được: Haiku tìm đủ số nên không câu nào báo thiếu. Ở 3 câu P7 (có số bị xóa) hai bên lặp như nhau, 2 trên 3 | Giữ chữ cũ |

Không câu nào từ đúng thành sai.

## Vòng 2 (viết TRƯỚC khi chạy): mỗi lần chỉ đổi một chỗ
- **P7:** 3 câu cũ, chữ cũ và chữ mới, thêm 2 lượt mỗi bên (12 bài). Đề nghị chữ mới nếu cả 6 bài tính hai vế cùng một cách, và chữ cũ có ít nhất 2 trên 6 bài khác cách.
- **P5:** 8 câu cũ với câu: "answer clearly and briefly, as a list or table when several items are asked for, and add only what a note asks for." (8 bài, so với chữ cũ ở vòng 1). Đề nghị nếu nêu đủ ghi chú và không bài nào thừa ý hơn chữ cũ.

## Vòng 2 (24/12, 20 bài): kết quả
- **P7: ĐẠT.** Chữ mới: 6 trên 6 bài tính hai vế cùng một cách. Chữ cũ: 3 trên 6 bài khác cách. Gộp hai vòng: chữ cũ khác cách 5 trên 9, chữ mới 0 trên 9. Đề nghị đưa vào prompt, chờ chủ dự án duyệt. Ghi thêm: một bài chữ mới viết "as the rule for one-sided comparisons requires", tức là nhắc tới quy tắc; cần theo dõi.
- **P5: KHÔNG ĐẠT.** Nêu ghi chú đủ 4 trên 4, nhưng 3 trên 8 bài thừa hơn chữ cũ (00757 kể thêm hai khách hàng của năm 2021, 03029 thêm bảng phụ, 01981 nói kết luận hai lần). Giữ chữ cũ.
- Giới hạn: Haiku, không phải DeepSeek; P7 chỉ có 3 câu dựng (tôi xóa số dư đầu kỳ của một bên), nên cho biết quy tắc có tác dụng, không cho biết ngoài thực tế gặp nhiều hay ít.
Bài trả lời: `haiku/answers/four/`, khóa: `haiku/key_four.json`, `haiku/key_four2.json`.

## So nội dung P5 (24/12, đối chiếu từng ý với đoạn trích, 3 câu dặn x 8 bài)
| | Câu đang dùng | Câu thử 1 | Câu thử 2 |
|---|---:|---:|---:|
| Đáp án đúng | 8 trên 8 | 8 trên 8 | 8 trên 8 |
| Có ý bịa, không có trong tài liệu | 0 | 0 | 0 |
| Dẫn sai nguồn | 0 | 1 (01981: 76.7 ghi cả [4] và [6], chỉ [6] có số này) | 0 |
| Nhắc kiểm trang gốc cho mọi số dùng | 4 trên 4 | 3 trên 4 (Costco bỏ sót tỷ lệ gia hạn) | 3 trên 4 (00757 bỏ sót số 18 %) |
| Có ý không ai hỏi | 1 (01981: tỷ lệ chậm trả nợ) | 3 | 3 |

P7: chủ dự án duyệt tối 24/12, đã vào mã (SYSTEM_V6 f1761e12bb7368a0).
