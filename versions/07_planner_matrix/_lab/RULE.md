# Thay planner, và đỡ khi planner sai hoặc hỏng: luật chấm viết TRƯỚC khi đo (17/12/2026)

Chỉ đo phần tìm kiếm, gold v2 (187 câu có bằng chứng, 5 đến 8 tài liệu mỗi câu). 0 lời gọi trả phí. Cấu hình tìm kiếm = sản phẩm (`v4`), chỉ thay **kế hoạch**.
Phát triển trên `dev` (129 câu); `test` (58 câu, công ty khác) chỉ xem khi đã khóa mã.

Kế hoạch = danh sách (câu tìm kiếm, tài liệu). Planner hôm nay là một lời gọi mô hình làm cả hai việc.

## Phần A. Thay planner hoàn toàn (không gọi mô hình nào)
| Mã | Tài liệu do ai chọn | Câu tìm kiếm do ai viết |
|---|---|---|
| P (sản phẩm) | planner | planner |
| A0 | không chọn: mọi tài liệu | chỉ câu hỏi gốc |
| A1 | mã (khớp tên công ty, năm: luật R5); không khớp thì mọi tài liệu | chỉ câu hỏi gốc |
| A2 | như A1 | mã: tên dòng trong bảng của chính các báo cáo + định nghĩa chuẩn của các tỷ số + câu hỏi đã bỏ tên công ty, năm |
| A3 | như A1 | A2 + tiêu đề mục của các đoạn tốt nhất ở lượt đầu, đem tìm ở mọi tài liệu (ý từ HiKEY, RDR2, IndexRAG) |

- **Thay được planner:** đủ bằng chứng thấp hơn P tối đa 2 câu trên 187, và không quá 1 câu trên test.
- **Làm đường lui khi planner hỏng (hết giờ, mô hình ngừng):** ròng >= +10 câu so với A1, số câu mất <= 1/4 số câu được, tăng ở cả dev lẫn test.

## Phần B. Chia lại việc, đỡ khi planner chọn nhầm tài liệu
| Mã | Cách làm |
|---|---|
| B0 (sản phẩm) | tài liệu được nêu tên mà kế hoạch bỏ sót nhận **một** lượt tìm bằng câu hỏi gốc |
| B1 | tài liệu bị bỏ sót nhận **mọi câu tìm kiếm** của planner, cộng câu hỏi gốc |
| B2 | tách vai: khi câu hỏi nêu tên công ty, **mã chọn tài liệu**, planner chỉ viết câu tìm kiếm; không nêu tên thì planner chọn như cũ |
| B3 | như B0, nhưng tài liệu bị bỏ sót nhận câu tìm kiếm do mã viết (A2) |

Đo trên kế hoạch thật và ba kiểu kế hoạch sai có sẵn (`plans_wrong_*`): bỏ sót một tài liệu (k3), đổi nhầm một (k4), đổi nhầm hết (k5).
- **Đạt:** kế hoạch thật ròng >= −1 câu; cả ba kiểu sai đều tăng, trung bình >= +5 điểm phần trăm.

## Giới hạn biết trước
- Kế hoạch sai là do ta tạo (tài liệu sai, câu tìm kiếm vẫn đúng), không phải lỗi thật; lỗi thật chỉ có 2/187 câu.
- Bảng định nghĩa tỷ số do mình viết từ kiến thức kế toán chung, trước khi xem câu nào sai.
