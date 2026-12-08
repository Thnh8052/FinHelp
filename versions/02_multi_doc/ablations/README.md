# Ablation: bằng chứng cho các phần đã gỡ hoặc đã đổi

Các thí nghiệm trong thư mục này **không** nằm trên bậc thang chính. Mỗi thí nghiệm ứng với một quyết định đã chốt, và các file ở đây là bằng chứng gốc cho quyết định đó. Mọi thí nghiệm dùng Gold v2: 187 câu được chấm, kế hoạch lấy từ snapshot pha 3.

Bậc thang tách từng yếu tố nằm ở [`../steps/`](../steps/).

## 1. `r5_full_vs_lane/`: "R5 đầy đủ" và "một làn câu hỏi"

Trước đây có hai cách xử lý một báo cáo được nêu tên mà planner bỏ sót:

- **R5 đầy đủ:** chép mọi câu hỏi con của planner sang báo cáo bị sót, rồi đổi tên công ty trong câu.
- **Một làn câu hỏi:** chỉ thêm một lượt tìm bằng câu hỏi gốc trên báo cáo đó.

| Bậc | R5 đầy đủ | Một làn câu hỏi |
|---|---|---|
| v3 | 165/187 | 166/187 |
| v4 | 165/187 | **167/187** |

**Quyết định (30/11/2026, PR #26):** quay lại cách "một làn câu hỏi".

Nguồn số liệu là `phase4_log_excerpt.txt`, trích từ log chạy thật đêm 30/11. Kết quả từng câu của lượt "R5 đầy đủ" đã bị lượt chạy sau ghi đè. Muốn tái tạo thì chạy `v4` trên commit `6940a2f`, nơi code R5 đầy đủ còn tồn tại.

## 2. `company_matching_new_vs_old/`: cách nhận tên công ty mới và cũ

Thí nghiệm giữ nguyên kế hoạch, cài đặt v4 và kho Chandra, chỉ đổi code nhận tên công ty.

| Bản | Code nhận tên | Sửa kế hoạch | page_compl |
|---|---|---|---|
| A | bản mới, `6940a2f` | một làn câu hỏi | 167/187 |
| B | bản cũ, `9bab31e` | một làn câu hỏi | 167/187 |

**Kết luận:** cách nhận tên mới cho đúng kết quả của cách cũ trên cả 187 câu. Khoảng chênh trước đó (165 so với 170 của đợt kiểm tra 26/11) đến từ R5 đầy đủ (mục 1), không đến từ cách nhận tên.

Script: `v4_attribution.py`, chạy với GPU, không gọi API.

## 3. `g3_forcing_vs_suggest/`: G3 khóa phạm vi và G3 chỉ gợi ý

Phần này chỉ chấm ở mức tài liệu (`doc_routing_strategies.py`, không cần GPU, không gọi API). Dữ liệu là kế hoạch pha 3 trên 187 câu.

| Cách chọn báo cáo | Đủ tài liệu | Khít |
|---|---|---|
| G3 khóa phạm vi (production cho tới `05a28ba`) | 179 (95,7 %) | 177 (94,7 %) |
| planner + R5 bổ sung (bậc thang v4) | **186 (99,5 %)** | 180 (96,3 %) |
| G3 gợi ý, planner được thêm báo cáo | 186 (99,5 %) | 182 (97,3 %) |
| planner một mình | 184 (98,4 %) | 184 (98,4 %) |
| R5 một mình | 187 (100 %) | 172 (92,0 %) |

- **Quyết định (01/12/2026, commit `d555b0c`):** G3 chỉ gợi ý. Production trùng bậc thang v4 ở mức tài liệu, trên kế hoạch pha 3 lẫn mọi bộ kế hoạch sai.
- Riêng G3 kém đi sau PR #25: ghép năm cho từng công ty làm G3 sót tài liệu ở 7/144 câu, trong khi trước đó chỉ sót 2/144 câu. Xem `g3_9bab31e.json`, `g3_05a28ba.json` và `g3_compare.py`.

## 4. `r5_cards_raw_vs_production/`: lỗi đo của bậc thang (đã sửa ngày 01/12/2026)

Production đưa cho R5 card mà `app/modules/chat/scope.catalog_card` dựng từ metadata của báo cáo: kỳ báo cáo, năm tài chính và các năm có trong bảng. Cho tới ngày 01/12, bậc thang `versions/` lại đưa trường `card` thô của danh mục, mà trường này **không có năm**. Hệ quả là R5 nêu **mọi** báo cáo của công ty được hỏi, bất kể năm. Chỉ v2, v3, v4 bị ảnh hưởng, vì v0 và v1 không có R5.

Bây giờ `production_cards()` gọi đúng hàm của production, và `test_r5_cards_are_the_production_cards` giữ cho hai bên không lệch nhau nữa.

| Mốc | page_compl, card thô (`raw_card_results/`) | page_compl, card production | Khít tài liệu, thô → production |
|---|---|---|---|
| v2 | 138/187 (73,80 %) | 139/187 (74,33 %) | 78,61 % → 96,26 % |
| v3 | 166/187 (88,77 %) | 168/187 (89,84 %) | 78,61 % → 96,26 % |
| v4 | 167/187 (89,30 %) | **169/187 (90,37 %)** | 78,61 % → **96,26 %** |

- **Chi phí của v4 giảm:** cặp rerank mỗi câu giảm từ 134,0 xuống 129,1. Đo live trên 30 câu, thời gian trung vị giảm từ 10,1 s xuống 8,9 s, p90 giảm từ 16,2 s xuống 13,5 s.
- **Ý nghĩa:** các số v2–v4 báo cáo ở pha 4 (trước ngày 01/12) thấp hơn thực tế một chút. Số đúng là cột "card production".
