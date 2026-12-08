# Số đo của production hiện tại (ANSWER_MODE = tool, decomposer không suy nghĩ), 08/12/2026

Thay cho các số câu trả lời trong `GRADES_SUMMARY.md` và `production_multi_doc/results/judge_summary.md` (đo 04/12 ở chế độ có suy nghĩ).
Không gọi API mới: chỉ tính lại từ kết quả đã lưu ở `05_latency/`.

| Mục | Chế độ cũ (think, 04/12) | Hiện tại (tool, 08/12) | Nguồn |
|---|---|---|---|
| Tìm kiếm một báo cáo `compl@6` | 86,67 % | 86,67 % (4 được / 4 mất) | `05_latency/vt03_decomposer_thinking/results/metrics.json` |
| Tìm kiếm nhiều báo cáo `page_compl` | 90,37 % (test 84,48 %) | không đổi (planner không đổi) | `02_multi_doc/` |
| FinanceBench 150, câu trả lời đúng | 132 (cùng cách chấm mù A/B); 140 theo cách chấm cũ dễ hơn | **130** | `05_latency/vt12_calc_tool/results/grading/` + `key.json` |
| Gold v2 200, gpt-6-luna | 181 (dev 128/140, test 53/60) | **180 (dev 130/140, test 50/60)**, 1 không trả lời | `05_latency/vt12_calc_tool/results/multi_nt_req_200/judge_luna.jsonl` |
| Gold v2 200, bộ chấm bằng code | 171 | 178 | `multi_nt_req_200/judge_summary.md` |
| Viết câu trả lời, một báo cáo (trung vị / p90 / max, giây) | 4,54 / 11,62 / 36,3 | 3,87 / 5,90 / 8,6 | `a_single/answers.jsonl` |
| Viết câu trả lời, nhiều báo cáo | 9,23 / 17,81 / 27,2 | 5,23 / 6,52 / 8,4 | `multi_nt_req_200/answers.jsonl` |
| USD mỗi câu (một / nhiều báo cáo) | 0,0027 / 0,0061 | 0,0024 / 0,0039 | như trên |

Lỗi tool mode FinanceBench (20 câu): sai kết luận 8, sai số/phép tính 7, từ chối do tìm thiếu 4, thiếu ý 1.
Dev/test của 6 câu không có trong score_trace lấy theo công ty (chia theo công ty): 5 dev, 1 test.

Lưu ý:
- FinanceBench chấm bằng subagent chấm mù A/B, không phải gpt-6-luna như Gold v2.
- Lượt Gold v2 chạy với prompt SYSTEM_V5_NT + tool_choice required (VT-12e). Backend sau đó chỉ đổi lời mô tả của công cụ tính (chỉ làm phép tính số); thay đổi này mới kiểm trên 2 câu.
