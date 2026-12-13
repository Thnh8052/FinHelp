# N2: Đánh giá mức bám nguồn (Faithfulness) cấp văn bản trên 344 câu trả lời cuối (11/12/2026)

Chấm toàn bộ 344 câu trả lời có sinh văn bản (150 FinanceBench + 194 MultiDoc-200; 6 câu MultiDoc-200 còn lại là câu từ chối cố định từ luật mã), dựng lại đúng các đoạn trích đã gửi (`request_sha` khớp 100 %), dùng cùng mô hình chấm `gpt-6-luna` (`reasoning_effort=low`, chế độ JSON). Tổng chi phí: **0.3587 USD**.

| Bộ | Số câu | Bám nguồn hoàn toàn (`grounded`) | Bám nguồn một phần (`partially_grounded`) | Không bám nguồn (`ungrounded`) | Có mâu thuẫn ngữ cảnh |
|---|---|---|---|---|---|
| FinanceBench | 150 | 93 (62.0 %) | 45 (30.0 %) | 12 (8.0 %) | 8 (5.3 %) |
| MultiDoc-200 | 194 | 111 (57.2 %) | 70 (36.1 %) | 13 (6.7 %) | 10 (5.2 %) |
| **Gộp 344 câu** | 344 | 204 (59.3 %) | 115 (33.4 %) | 25 (7.3 %) | 18 (5.2 %) |

## Phân loại nguyên nhân thiếu bám nguồn (gộp 344 câu)

- `ungrounded_text_claim`: 109
- `contradiction`: 17
- `wrong_attribution_or_period`: 8
- `ungrounded_figure`: 5
- `unjustified_refusal`: 1

## Đối chiếu với kết quả chấm đúng/sai và kiểm tra số bằng mã

- Trong 298 câu được chấm **đúng**: 188 câu bám nguồn hoàn toàn (63.1 %).
- Trong 46 câu được chấm **không đúng**: 16 câu vẫn bám nguồn hoàn toàn (34.8 %, tức sai do định nghĩa/thiếu ý/thiếu ngữ cảnh chứ không bịa).
- Trong 314 câu **không có phát hiện nào** từ bước kiểm tra số bằng mã: bộ chấm văn bản phát hiện thêm 120 câu thiếu bám nguồn (trong đó 20 câu `ungrounded`).
