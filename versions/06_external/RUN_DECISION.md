# Nên chạy phần nào? (09/12, để chủ dự án quyết định)

Mục đích: chọn ra phần đo nào thật sự thêm thông tin so với hai bộ đã có số:
- **FinanceBench 150**: một tài liệu, câu hỏi do người soạn;
- **Gold v2 200**: nhiều tài liệu, phần lớn do mô hình soạn.

Dữ liệu cho mọi phần đều đã chuẩn bị (xem `DATA_MANIFEST.md`). Mục "Trạng thái PDF" ở cuối file ghi những gì còn thiếu. Chưa phần nào được chạy, chưa gọi API.

## 0. Gold v2 200 có đáng tin không? (kiểm 09/12)

Chi tiết ở `GOLD_V2_AUDIT_2026-12-09.md`; code `gold_audit.py` có test. Kiểm không gọi mô hình, so từng câu với PDF gốc.

**Không tìm thấy bằng chứng bịa, con số bịa hay phép tính sai:**
- 780/780 đoạn bằng chứng có thật ở đúng trang;
- 655/655 con số đầu vào nằm trong chính đoạn bằng chứng;
- 150/150 phép tính chạy lại ra đúng đáp án;
- 388 số trong bảng lấy đúng cột năm (21 cờ đọc tay đều đúng);
- mọi con số trong câu trả lời mẫu đều có nguồn.

**Định nghĩa** khớp với định nghĩa người soạn FinanceBench ở mọi chỉ số trùng (ROA, các vòng quay, vốn lưu động, dòng tiền tự do, tỉ lệ chi trả cổ tức, các biên lợi nhuận).

**3 câu cho phép hai định nghĩa**, giữ nguyên theo quy tắc "đúng một định nghĩa thì giữ":
- `mdg_b15_001` (biên lợi nhuận ròng Walmart 3,37 % hay 3,46 %) lệch quá mức 2 % mà giám khảo chấp nhận → nên thêm giá trị thứ hai vào đáp án chuẩn.
- Hai câu CVS lệch nhỏ, không ảnh hưởng điểm.

**Chưa kiểm:** câu hỏi đọc có tự nhiên / có mơ hồ không, và 37 câu trả lời dạng chữ có đủ ý không. Có hai cách để phủ phần này: chủ dự án đọc tay khoảng 30 câu, hoặc giám khảo đọc cả 200 câu (dưới 0,5 USD, cần đồng ý).

**Ý nghĩa cho bảng dưới:** con số 180/200 trên Gold v2 không bị thổi phồng bởi đáp án sai. Điểm yếu còn lại của Gold v2 là **ai soạn câu hỏi**, không phải đáp án sai. Đó là lý do phần D (Multi-Doc-2025, do người khác soạn) vẫn đáng chạy.

## 1. Multi-Doc-2025 là gì, có đo được đường nhiều tài liệu không?

**Nguồn và giấy phép.**
- Bộ câu hỏi công khai (CC-BY-4.0) đi kèm bài báo HC-RAG (arXiv 2608.12335).
- Gồm 2.327 câu trên 179 bản 10-K của 87 công ty S&P 500, năm tài chính 2022–2024.
- Bộ chia train/val/test theo công ty. Ta không huấn luyện gì nên dùng được cả ba phần.

**Năm nhóm câu.**

| Nhóm | Số câu | Nội dung | Cần mấy tài liệu |
|---|---|---|---|
| S1, S2 | 800 + 494 | Một công ty, một năm | 1 → **không dùng** (trùng vai trò FinanceBench) |
| S3 | 243 | Một công ty qua 3 năm 2022–2024 | 3 theo nhãn, nhưng thường **1 là đủ** (xem dưới) |
| S4 | 668 | Hai công ty cùng ngành, năm 2024 | 2 → **nhiều tài liệu thật** |
| S5 | 122 | Hai công ty × hai năm | 4 → **nhiều tài liệu thật** |

**Có đo được đường nhiều tài liệu không? Có, nhưng chỉ đo được câu trả lời.**
- S4 và S5 buộc phải lấy số liệu từ báo cáo của hai công ty khác nhau. Vì vậy chúng kiểm tra đúng việc của đường nhiều tài liệu: chọn đúng file trong workspace, rồi tìm và ghép số liệu từ hai file. Đây là bộ duy nhất ta có mà **người khác soạn** cho việc này.
- Biết trước cần những file nào (từ trường `companies` và `years_required`), nên đo được "chọn file có đúng không".
- **Không có trang bằng chứng**, nên không đo được "đoạn gửi cho mô hình có chứa trang đúng không" như Gold v2. Chỉ chấm được câu trả lời bằng `judge.py`, vì đáp án là một câu văn có số.

**Các vấn đề chất lượng đã kiểm, cần biết trước khi tin con số.**
1. **Câu hỏi được mô hình viết từ một đoạn trích chứ không phải từ cả báo cáo**, rồi một chuyên gia rà lại.
   - Trong 1.033 câu nhiều tài liệu, khoảng 435 câu có dấu vết của đoạn trích: "based solely on the provided text", "X's content does not mention…", "what word is present in FY2022 but absent in FY2024". Khi cả báo cáo nằm trong workspace thì đáp án chuẩn của những câu này sai, nên **đã loại**.
   - Câu chỉ có chữ (so sánh chiến lược, rủi ro) cũng loại, vì khó chấm.
2. **13 file bị ghi sai năm.** Đã kiểm bằng thẻ `dei:DocumentFiscalYearFocus` trong chính file gốc.
   - Ví dụ: file "AMZN 2024" thật ra là 10-K năm 2023, nên đáp án chuẩn ghi "doanh thu 2024 là 574,8 tỷ USD", trong khi con số thật của 2024 là 638 tỷ.
   - Các file sai năm: AMZN (2 file), GOOGL 2024, BRK-B, JNJ, TSLA (mỗi công ty 3 file), WMT 2022.
   - Mọi câu cần các file này **đã bị loại**: 40 câu.
3. **Nhiều câu S3 là "nhiều tài liệu giả".** Bản 10-K 2024 đã có báo cáo kết quả kinh doanh của 2022, 2023 và 2024, nên câu như "EPS 2022–2024 thay đổi thế nào" chỉ cần một file. Gold v2 cũng gặp đúng vấn đề này ở 11 câu.
4. Một số câu S4 ghép hai công ty một cách gượng, ví dụ "TSLA giao bao nhiêu xe và TGT có bao nhiêu nhãn hàng trên 1 tỷ USD". Câu vẫn cần hai file nên vẫn đo được việc tìm đoạn, nhưng không giống câu người dùng thật hỏi.

**Sau khi lọc** (code: `multidoc_pool.py`, có test):

| Lựa chọn | Số câu | Số 10-K cần parse | Ghi chú |
|---|---|---|---|
| **S4** | 135 | 48 (đều năm 2024) | Ít file nhất cho mỗi câu |
| **S4 + S5** | 181 | 90 | S5 thêm 46 câu nhưng cần thêm 42 file |
| S3 | 85 | 63 | Phần lớn một file là đủ |
| Tất cả | 266 | 115 | |

→ **Bộ công khai không đủ 300–400 câu nhiều tài liệu thật sau khi lọc sạch.** Có thể bù bằng Fin-RATE, nhưng Fin-RATE có đáp án dài và trộn nhiều loại hồ sơ. Tôi đề xuất **dùng 135–181 câu sạch, không độn cho đủ số**: 181 câu cho sai số khoảng ±5 điểm phần trăm.

## 2. Bảng đề xuất

Cách đọc:
- "Mới" là điều phần này đo được mà FinanceBench 150 và Gold v2 200 chưa đo.
- Tiền chỉ tính gọi mô hình; parse báo riêng sau khi chạy thử.

| # | Phần | Số câu | Mới so với FB150 + Gold200 | Trùng | Tốn | Đề xuất |
|---|---|---|---|---|---|---|
| A | Chạy lại FB150 + Gold200 trên commit cuối, chấm cùng một giám khảo, 30 + 30 câu đo ổn định, chấm tay 60 câu | 350 + 120 | Số chốt cùng commit; người và máy chấm có đồng ý không; câu trả lời có ổn định không | — (đây là gốc) | ~1,8 USD, cần GPU | **Nên** (bắt buộc) |
| C | FinDER, câu hỏi thật kiểu viết tắt, 31 bản 10-K | 398 | Câu hỏi giống người dùng thật; công ty khác hẳn FB/Gold (chỉ AMD, AMZN trùng tên) | Cùng đường một tài liệu với FB150 | ~0,4 USD; parse 4.540 trang; cần GPU | **Nên**. Giảm số câu không đỡ parse, vì tốn kém nằm ở số trang |
| D-S4(+S5) | Multi-Doc-2025, nhiều công ty | 135 (181) | Đường nhiều tài liệu trên câu **người khác soạn**: trả lời câu hỏi của hội đồng "có chỉ đúng trên bộ tự soạn không" | Cùng đường với Gold200, khác người soạn | ~0,7–1 USD; parse 48 (90) file; cần GPU | **Nên**. S4 trước; thêm S5 nếu còn thời gian |
| B1-độc lập | T2-RAGBench, đưa sẵn văn bản sạch | 300 | Một con số so được trực tiếp với bài báo; tách riêng bước viết câu trả lời và công cụ tính | Ít | ~0,6 USD, không cần GPU, không parse | **Nên** (rẻ, nhanh) |
| B-thang B1 + B2 | Văn bản sạch, rồi đoạn do parser của ta tạo từ trang đúng | 148 + 154 | Mất bao nhiêu điểm **do parse**, trên 38 báo cáo khác hẳn (10-K cũ 2001–2017; báo cáo thường niên ngoài Mỹ ít hình như Metro AG, Auto-Trader, STMicro) | Không | ~0,6 USD; parse chỉ 119 trang đúng; không cần GPU | **Nên** |
| B3 | Cả báo cáo T2 qua đường production một tài liệu | 302 | Mất bao nhiêu **do tìm đoạn** trên 38 báo cáo này | Trùng nhiều với C và FB150 (cũng là đường một tài liệu trên cả báo cáo) | ~0,6 USD; parse khoảng 6.000–8.000 trang; cần GPU | **Chưa**. Chỉ chạy nếu B2 cho thấy parse ổn và muốn thêm một số đo thứ ba cho đường một tài liệu |
| C-viết lại | FinDER với câu hỏi được viết lại đầy đủ | 398 | Tách ảnh hưởng của câu viết tắt | — | ~0,3 USD + mô hình viết lại | **Chưa**. Chỉ chạy nếu C tụt nhiều so với FB150 |
| D-S3 | Multi-Doc-2025, một công ty qua 3 năm | 85 | Ít: phần lớn một file là đủ | Gold200 có 60 câu nhiều năm | parse thêm 63 file | **Không** |
| D-hành vi | 20–40 câu injection / không có đáp án / ngoài phạm vi / mơ hồ | 20–40 | Chỉ một điều mới: injection cài **trong PDF** chạy qua cả luồng nhiều tài liệu | Đã có `security_set` (66 tấn công + 40 câu hợp lệ), BEHAVIOR_CHECK 47 câu live, Gold200 13 câu hành vi | ~0,2 USD | **Chưa**. Nếu làm thì chỉ làm khoảng 8 câu injection trong PDF |
| — | Fin-RATE, MMLongBench, LOFin, ConvFinQA | — | — | — | — | **Không** |

**Nếu chạy theo đề xuất** (A + C + D-S4 + B1-độc lập + B-thang B1/B2):
- Khoảng 350 câu cũ + 398 + 135 + 300 + 302 câu.
- Tiền gọi mô hình khoảng 4 USD.
- Parse: 4.540 trang FinDER, khoảng 7.000 trang 10-K cho S4 (48 file), 119 trang T2.

## 3. Thứ tự gợi ý

1. **A** (cần GPU). Dừng báo cáo.
2. **B1-độc lập + B-thang B1** (không cần GPU, chạy được ngay khi đồng ý chi khoảng 1 USD). Dừng báo cáo.
3. **Chạy thử parse gộp** cho FinDER, D-S4 và trang đúng của T2: đếm trang scan cần Chandra, rồi báo tiền parse.
4. **B2, C, D-S4** (cần GPU). Mỗi phần xong dừng báo cáo.
5. Sau đó mới quyết định B3, S5, C-viết lại, câu hành vi.

## 4. Trạng thái PDF (09/12)

Cập nhật cuối ngày 09/12. Nguồn và sha256 của từng file ở `reports/sources.tsv` và `multidoc2025/pdf/sources_A.tsv`; file bị loại để ở `_inbox/rejected/`.
- **T2-RAGBench: xong, 38/38.** Woolworths và TCS đã bỏ khỏi B-thang theo quyết định của chủ dự án (annual report nhiều hình, máy không tải được) → 302 câu. `t2_check.py` (đã sửa: TAT-DQA chỉ có `context`, có test) khớp trang 299/302 câu; 3 câu không khớp đều ở american-tower-corporation 2019. Đo hình: không file nào quá 16,4 % trang có hình lớn (national-storage-reit 11/67), không trang đáp án nào có hình lớn. American Tower 2007 bản SEC là ảnh scan, đã thay bằng bản annualreports.com.
- **Multi-Doc-2025 S4**: có 47/48 → dùng được 127/135 câu. Mỗi file có "Form 10-K", lớp chữ đọc được, đúng năm tài chính 2024 (ARS trên EDGAR chọn theo ngày nộp cạnh 10-K; annualreports.com; 8 file chủ dự án tải tay từ IR). Bản ARS trên EDGAR có lớp chữ hỏng (mã ký tự lệch) ở NVDA, GS, CHTR, COST, MO, O, VZ, đã thay hết trừ CHTR. Còn thiếu CHTR (8 câu): link PDF chính thức trên ir.charter.com có trong `LINKS_TO_DOWNLOAD.md`, trang chặn script. File sai kỳ (năm tài chính 2023) và file lớp chữ hỏng để ở `_inbox/rejected/`. S5, S3: chưa tải.
- **FinDER**: đủ 31/31 PDF (đã kiểm).

Link cho file còn thiếu: `versions/_data/external/LINKS_TO_DOWNLOAD.md` (đầu file).
