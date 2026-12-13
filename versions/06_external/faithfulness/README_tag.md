# N2: Đánh giá mức bám nguồn (Faithfulness) cấp văn bản trên 344 câu trả lời cuối (11/12/2026)

Chấm toàn bộ 344 câu trả lời có sinh văn bản (150 FinanceBench + 194 MultiDoc-200; 6 câu MultiDoc-200 còn lại là câu từ chối cố định từ luật mã), dựng lại đúng các đoạn trích đã gửi (`request_sha` khớp 100 %), dùng cùng mô hình chấm `gpt-6-luna` (`reasoning_effort=low`, chế độ JSON). Tổng chi phí: **0.3565 USD**.

| Bộ | Số câu | Bám nguồn hoàn toàn (`grounded`) | Bám nguồn một phần (`partially_grounded`) | Không bám nguồn (`ungrounded`) | Có mâu thuẫn ngữ cảnh |
|---|---|---|---|---|---|
| FinanceBench | 150 | 89 (59.3 %) | 42 (28.0 %) | 19 (12.7 %) | 12 (8.0 %) |
| MultiDoc-200 | 194 | 112 (57.7 %) | 64 (33.0 %) | 18 (9.3 %) | 8 (4.1 %) |
| **Gộp 344 câu** | 344 | 201 (58.4 %) | 106 (30.8 %) | 37 (10.8 %) | 20 (5.8 %) |

## Phân loại nguyên nhân thiếu bám nguồn (gộp 344 câu)

- `ungrounded_text_claim`: 105
- `contradiction`: 17
- `ungrounded_figure`: 13
- `wrong_attribution_or_period`: 8

## Đối chiếu với kết quả chấm đúng/sai và kiểm tra số bằng mã

- Trong 294 câu được chấm **đúng**: 188 câu bám nguồn hoàn toàn (63.9 %).
- Trong 50 câu được chấm **không đúng**: 13 câu vẫn bám nguồn hoàn toàn (26.0 %, tức sai do định nghĩa/thiếu ý/thiếu ngữ cảnh chứ không bịa).
- Trong 329 câu **không có phát hiện nào** từ bước kiểm tra số bằng mã: bộ chấm văn bản phát hiện thêm 131 câu thiếu bám nguồn (trong đó 31 câu `ungrounded`).
