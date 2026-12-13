# Kiểm lại Gold v2 (200 câu) — 09/12

**Câu hỏi:** 200 câu Gold v2 phần lớn do mô hình soạn. Câu hỏi và đáp án chuẩn có chính xác không, có chi tiết nào bịa không? Với chỉ số có nhiều định nghĩa, đáp án chuẩn có đúng theo ít nhất một định nghĩa được chấp nhận không?

**Cách làm:**
- Không gọi mô hình nào.
- So từng câu với chính PDF gốc (`versions/_data/data/pdfs/heldout_50/`).
- So định nghĩa công thức với định nghĩa mà người soạn FinanceBench viết thẳng vào câu hỏi.

Code: `versions/06_external/gold_audit.py`, có test `test_gold_audit.py`. Kết quả thô: `versions/_data/outputs/gold_audit/audit_raw.jsonl`.

## Kết luận ngắn

**Không tìm thấy câu nào có bằng chứng bịa, con số bịa hoặc phép tính sai.** Đã kiểm 6 lớp, xếp từ chắc chắn nhất trở xuống:

| # | Kiểm gì | Kết quả |
|---|---|---|
| 1 | Mỗi đoạn bằng chứng có thật trong PDF, đúng trang ghi trong gold | **780/780** |
| 2 | Mỗi con số đầu vào có trên trang bằng chứng và nằm trong chính đoạn bằng chứng đó | **655/655** |
| 3 | Chạy lại chương trình tính của từng câu ra đúng đáp án chuẩn (sai lệch ≤ 0,5 %) | **150/150** câu có chương trình (50 câu còn lại là tra cứu chữ hoặc câu hành vi, không có phép tính) |
| 4 | Số trong bảng lấy đúng cột năm (không lấy nhầm cột năm trước) | 388 số kiểm được; 21 số bị bộ kiểm cờ, **đọc tay cả 21 đều đúng** (xem ghi chú) |
| 5 | Mọi con số viết trong câu trả lời mẫu đều có nguồn: lấy từ đầu vào, từ đáp án chuẩn, từ bằng chứng, hoặc là hiệu/tỉ số của chúng | 36 câu bị cờ, **đọc tay đều có nguồn** (xem ghi chú) |
| 6 | Định nghĩa công thức khớp với định nghĩa người soạn FinanceBench dùng | Khớp mọi chỉ số FinanceBench có định nghĩa. Có 3 câu cho phép hai định nghĩa (mục 4) |

**Phép thử đối chứng** để chắc bộ kiểm không dễ dãi: cố ý đem đoạn bằng chứng so với một trang sai (lệch 7 trang).
- Chỉ 3/780 đoạn vẫn "tìm thấy", nghĩa là kiểm 1 phân biệt rất tốt.
- Kiểm 2 khi bỏ chuỗi số gốc thì 66/655 số vẫn "tìm thấy" trên trang sai (10 %), vì những số nhỏ như 91 hay 2019 xuất hiện ở khắp nơi. Vì vậy kiểm 2 dựa vào điều kiện chặt hơn: con số phải nằm trong chính đoạn bằng chứng, mà đoạn đó đã được kiểm 1 xác nhận có thật.

## Ghi chú cho kiểm 4 và 5

**Kiểm 4 (cột năm).** Bộ kiểm giả định cột đầu tiên là năm của báo cáo. 21 cờ đều là trường hợp giả định đó không đúng:
- Bảng của Amazon xếp năm cũ trước (2016, 2017, 2018).
- Bảng phân khúc của J&J và PepsiCo, bảng số cửa hàng của Costco có thứ tự cột khác.
- Bảng AMD có ký hiệu "$" nằm cùng dòng với số.

Đã đối chiếu tay từng số với trang PDF và với số liệu công bố, ví dụ: doanh thu Amazon 2018 là 232.887; AWS 2018 là 25.655 / 7.296; tiền mặt AMD cuối 2017 là 1.185; tổng tài sản General Mills ngày 31/5/2020 là 30.806,7; Costco có 782 kho cuối FY2019.

167 số còn lại (con số không nằm thành hàng bảng tách được, hoặc thuộc báo cáo quý) không kiểm được cột, nhưng đã qua kiểm 1 và kiểm 2.

**Kiểm 5 (số trong câu trả lời).** 36 câu bị cờ vì một trong ba lý do:
1. Hiệu số giữa hai tỉ lệ, ví dụ "giảm 77,63 điểm %" = 92,64 − 15,01; "cao hơn 1.420 triệu" = 4.876 − 3.455,981.
2. Ngày tháng hoặc số hiệu ("Dec 31", "CFA #28").
3. Câu hành vi có nêu số liệu nhưng không kèm bằng chứng.

Đã soát tay cả ba nhóm, ví dụ: doanh thu quý 3/2022 của Foot Locker là 2.173; Apple quý 3 FY23 là 81.797; MGM 2016 là 9.455,1; doanh thu kỹ thuật số của Activision chiếm 5.479/7.017 = 78,1 % và 6.658/8.086 = 82,3 %. Đều đúng.

## Đối chiếu định nghĩa với bộ người soạn (FinanceBench)

Người soạn FinanceBench viết định nghĩa thẳng vào câu hỏi. Gold v2 dùng **cùng** định nghĩa ở mọi chỉ số trùng:

| Chỉ số | FinanceBench định nghĩa | Gold v2 dùng | Khớp |
|---|---|---|---|
| ROA | lợi nhuận ròng ÷ tổng tài sản bình quân hai năm | như vậy (`mdg_sup_009`) | ✓ |
| Vòng quay tài sản cố định | doanh thu ÷ PP&E bình quân | như vậy (`mdg_sup_006`) | ✓ |
| Vòng quay hàng tồn kho | giá vốn ÷ tồn kho bình quân | như vậy (`mdg_sup_001`) | ✓ |
| Vòng quay tổng tài sản | doanh thu ÷ tổng tài sản bình quân | như vậy (`mdg_sup_007`) | ✓ |
| Vốn lưu động / hệ số vốn lưu động | TS ngắn hạn − nợ ngắn hạn / TS ngắn hạn ÷ nợ ngắn hạn | như vậy | ✓ |
| Dòng tiền tự do | dòng tiền HĐKD − capex | như vậy | ✓ |
| Tỉ lệ chi trả cổ tức | cổ tức tiền mặt đã trả ÷ lợi nhuận ròng thuộc cổ đông | như vậy (câu Microsoft dùng "declared" vì câu hỏi ghi rõ "declared") | ✓ |
| Biên lợi nhuận hoạt động / gộp / ròng | lợi nhuận tương ứng ÷ doanh thu | như vậy | ✓ |

Các chỉ số FinanceBench không định nghĩa (ROE, hệ số nhân vốn, hệ số thanh toán nhanh, hệ số tiền mặt, khả năng trả lãi, thuế suất hiệu dụng) đều theo danh mục tỉ số của CFA. Câu hỏi hoặc câu trả lời có nêu rõ định nghĩa đang dùng.

## Câu cho phép hai định nghĩa: vẫn giữ, nhưng nên chấp nhận cả hai đáp án

Đúng như quy tắc bạn đặt, gold đúng theo một định nghĩa thì giữ nguyên. Nhưng nếu câu hỏi không nói rõ định nghĩa, hệ thống trả lời theo định nghĩa còn lại sẽ bị chấm sai. Giám khảo hiện chỉ chấp nhận sai lệch 2 %.

| Câu | Gold dùng | Định nghĩa khác | Lệch |
|---|---|---|---|
| `mdg_b15_001` biên lợi nhuận ròng FY2015 | lợi nhuận thuộc cổ đông công ty: Walmart 3,37 %, Costco 2,05 % | lợi nhuận hợp nhất (gồm cổ đông thiểu số): Walmart 3,46 %, Costco 2,07 % | 2,7 % với Walmart; thứ hạng không đổi |
| `mdg_b03_011` chi phí lãi vay / doanh thu CVS | lãi vay gộp (859) | lãi vay ròng (838): 0,55 % thay vì 0,56 % | dưới 2 %, không ảnh hưởng chấm |
| `mdg_b03_010` tỉ lệ chi trả cổ tức CVS | cổ tức đã trả | cổ tức công bố | nhỏ |

→ Đề xuất: thêm giá trị theo định nghĩa thứ hai vào `answer_spec` của `mdg_b15_001`, hoặc chỉ ghi chú cho người chấm. Chưa sửa gì.

## Những gì việc kiểm này KHÔNG bao được

1. **Câu hỏi có tự nhiên không, có mơ hồ không.** Đây là việc đọc. Bộ kiểm chỉ bảo đảm đáp án đúng với tài liệu. 11 câu "nhiều tài liệu giả" (báo cáo mới đã chứa số của năm cũ) đã biết từ trước, xem `GOLD_V2_REPORT.md` mục 8.3.
2. **Cột năm của 167 số** không tách được thành hàng bảng (xem trên).
3. **Câu tra cứu chữ** (37 câu dạng chữ hoặc danh sách, ví dụ định nghĩa, tên kiểm toán, phân khúc): đã kiểm đoạn bằng chứng có thật và số trong câu trả lời có nguồn, nhưng chưa kiểm câu trả lời có tóm tắt đủ ý không.

Nếu muốn phủ ba điểm này, có hai cách:
- Chủ dự án đọc tay mẫu 30 câu.
- Hoặc cho giám khảo (gpt-6-luna) đọc câu hỏi + đáp án + trang bằng chứng và trả lời "đúng / mơ hồ / sai". Ước tính dưới 0,5 USD cho 200 câu; **cần bạn đồng ý trước khi chạy**.
