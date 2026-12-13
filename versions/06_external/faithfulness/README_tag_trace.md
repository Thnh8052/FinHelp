# N2: Đánh giá mức bám nguồn (Faithfulness) cấp văn bản trên 344 câu trả lời cuối (11/12/2026)

Chấm toàn bộ 20 câu trả lời có sinh văn bản (150 FinanceBench + 194 MultiDoc-200; 6 câu MultiDoc-200 còn lại là câu từ chối cố định từ luật mã), dựng lại đúng các đoạn trích đã gửi (`request_sha` khớp 100 %), dùng cùng mô hình chấm `gpt-6-luna` (`reasoning_effort=low`, chế độ JSON). Tổng chi phí: **0.0200 USD**.

| Bộ | Số câu | Bám nguồn hoàn toàn (`grounded`) | Bám nguồn một phần (`partially_grounded`) | Không bám nguồn (`ungrounded`) | Có mâu thuẫn ngữ cảnh |
|---|---|---|---|---|---|
| FinanceBench | 12 | 4 (33.3 %) | 5 (41.7 %) | 3 (25.0 %) | 2 (16.7 %) |
| MultiDoc-200 | 8 | 3 (37.5 %) | 2 (25.0 %) | 3 (37.5 %) | 3 (37.5 %) |
| **Gộp 344 câu** | 20 | 7 (35.0 %) | 7 (35.0 %) | 6 (30.0 %) | 5 (25.0 %) |

## Phân loại nguyên nhân thiếu bám nguồn (gộp 344 câu)

- `ungrounded_text_claim`: 7
- `contradiction`: 3
- `wrong_attribution_or_period`: 2
- `ungrounded_figure`: 1

## Đối chiếu với kết quả chấm đúng/sai và kiểm tra số bằng mã

- Trong 0 câu được chấm **đúng**: 0 câu bám nguồn hoàn toàn (0.0 %).
- Trong 20 câu được chấm **không đúng**: 7 câu vẫn bám nguồn hoàn toàn (35.0 %, tức sai do định nghĩa/thiếu ý/thiếu ngữ cảnh chứ không bịa).
- Trong 18 câu **không có phát hiện nào** từ bước kiểm tra số bằng mã: bộ chấm văn bản phát hiện thêm 12 câu thiếu bám nguồn (trong đó 5 câu `ungrounded`).
