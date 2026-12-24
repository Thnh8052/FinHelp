# VT-13: lần viết cuối không có công cụ, giới hạn 7 vòng (viết trước khi có số, 19/12/2026)

Mã đo: `calculator.py` + `tool_func.py` của nhánh `fix/tool-last-round`; đoạn trích, câu hỏi, prompt lấy từ lượt đo đã chốt (mã băm yêu cầu phải trùng).
API: DeepSeek, trần 0,20 USD (bạn đồng ý 19/12). Không chấm bằng LLM; đối chiếu đáp án bằng mắt và bộ chấm bằng mã.

- **T1, lỗi thật:** 4 yêu cầu đã từng hiện mã thô (2 câu MultiDoc-200, 2 câu truy xuất nền FinanceBench), mỗi câu 3 lượt, mã mới chạy tự nhiên.
- **T2, ép kết thúc sớm:** 12 câu từng cần từ 3 lần gọi (6 mỗi bộ, hạt giống 20261219). Cho tính 1 vòng rồi bắt viết: cách cũ (`tools` + `none`) và cách mới (hội thoại không công cụ) trên cùng vòng 1.
- **T3, trường hợp xấu nhất:** 2 câu bị ép gọi công cụ cả 7 vòng, để đo token và thời gian của 8 lần gọi.

Đạt khi: (a) 0 câu của mã mới có mã thô hoặc rỗng ở T1, T2, T3; (b) T1: trung vị thời gian không quá mức suy nghĩ của nhóm câu 3+ lần gọi (13,23 s) và chi phí không quá 0,0074 USD.
Không đạt (a): không gộp. Không đạt (b): báo lại và xét quay về suy nghĩ.

Thêm sau khi thấy T1 (câu 04103 cần 6 đến 7 lần gọi): **T4**, chạy chế độ suy nghĩ của production trên đúng các yêu cầu dài nhất (04103 ba lượt, hai câu T3 mỗi câu một lượt) để so token, thời gian, độ đúng. Vẫn trong trần 0,20 USD.

## Kết quả (19/12/2026, 0,1635 USD)

- T2: cách kết thúc cũ hiện mã thô 3/12 câu, cách mới 0/12. Toàn bộ 26 câu trả lời của mã mới: 0 mã thô, 0 rỗng.
- T1: trung vị 4,5 giây, đắt nhất 0,0052 USD mỗi câu: đạt (b).
- 04103 (dài nhất gặp tự nhiên): công cụ 6 đến 7 lần gọi, 8,0 / 8,5 / 8,7 giây; suy nghĩ 12,6 / 9,3 / 8,9 giây. Cả sáu lượt đều đúng (-3,70).
- T3 (ép đủ 7 vòng, không xảy ra tự nhiên): 8,9 và 7,9 giây; suy nghĩ trên hai câu đó 3,7 và 5,6 giây.
- Chạm giới hạn 7 vòng tự nhiên: 0 lượt.
- Câu hỏi tiếng Việt (3 câu, ép dừng sau 1 vòng, `results_vi.jsonl`, 0,0180 USD): cả ba trả lời bằng tiếng Việt, đúng số, không có mã thô.
- Đã gộp vào `main` (aac7f61).
