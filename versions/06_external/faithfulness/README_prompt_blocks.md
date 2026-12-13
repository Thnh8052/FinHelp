# N2: Đánh giá mức bám nguồn (Faithfulness) cấp văn bản trên 344 câu trả lời cuối (11/12/2026)

Chấm toàn bộ 40 câu trả lời có sinh văn bản (150 FinanceBench + 194 MultiDoc-200; 6 câu MultiDoc-200 còn lại là câu từ chối cố định từ luật mã), dựng lại đúng các đoạn trích đã gửi (`request_sha` khớp 100 %), dùng cùng mô hình chấm `gpt-6-luna` (`reasoning_effort=low`, chế độ JSON). Tổng chi phí: **0.0399 USD**.

| Bộ | Số câu | Bám nguồn hoàn toàn (`grounded`) | Bám nguồn một phần (`partially_grounded`) | Không bám nguồn (`ungrounded`) | Có mâu thuẫn ngữ cảnh |
|---|---|---|---|---|---|
| FinanceBench | 22 | 12 (54.5 %) | 6 (27.3 %) | 4 (18.2 %) | 2 (9.1 %) |
| MultiDoc-200 | 18 | 6 (33.3 %) | 9 (50.0 %) | 3 (16.7 %) | 3 (16.7 %) |
| **Gộp 344 câu** | 40 | 18 (45.0 %) | 15 (37.5 %) | 7 (17.5 %) | 5 (12.5 %) |

## Phân loại nguyên nhân thiếu bám nguồn (gộp 344 câu)

- `ungrounded_text_claim`: 15
- `wrong_attribution_or_period`: 3
- `ungrounded_figure`: 2
- `contradiction`: 2

## Đối chiếu với kết quả chấm đúng/sai và kiểm tra số bằng mã

- Trong 33 câu được chấm **đúng**: 15 câu bám nguồn hoàn toàn (45.5 %).
- Trong 7 câu được chấm **không đúng**: 3 câu vẫn bám nguồn hoàn toàn (42.9 %, tức sai do định nghĩa/thiếu ý/thiếu ngữ cảnh chứ không bịa).
- Trong 38 câu **không có phát hiện nào** từ bước kiểm tra số bằng mã: bộ chấm văn bản phát hiện thêm 21 câu thiếu bám nguồn (trong đó 6 câu `ungrounded`).
